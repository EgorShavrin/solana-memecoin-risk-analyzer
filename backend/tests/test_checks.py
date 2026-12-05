import pytest

from app.domain.constants import SOL_MINT
from app.domain.exit import QuoteOutcome, estimate_exit, simulate_round_trip
from app.domain.holders import check_concentration, holder_rows
from app.domain.liquidity import check_pool_depth, check_withdrawal_rights, select_pool
from app.domain.models import Certainty, LpInfo, Pool, Quote, Severity, Status, TokenAccount
from app.domain.token_checks import run_token_checks
from app.sources.parse import parse_dexscreener_pairs, parse_mint_account

from . import samples
from .addrs import DEV, LP_MINT, MINT, POOL_PUMPSWAP, POOL_RAY, WHALE, addr


def mint(**kw):
    return parse_mint_account(MINT, samples.rpc_mint(**kw))


def by_id(findings):
    return {f.id: f for f in findings}


# ---------- token settings ----------

def test_safe_spl_token_passes():
    f = by_id(run_token_checks(mint()))
    assert f["mint_authority"].status is Status.OK
    assert f["freeze_authority"].status is Status.OK
    assert set(f) == {"mint_authority", "freeze_authority"}


def test_active_authorities_are_critical_with_evidence():
    f = by_id(run_token_checks(mint(mint_authority=DEV, freeze_authority=WHALE)))
    assert f["mint_authority"].severity is Severity.CRITICAL
    assert f["mint_authority"].certainty is Certainty.CONFIRMED
    assert DEV in [e.address for e in f["mint_authority"].evidence]
    assert WHALE in [e.address for e in f["freeze_authority"].evidence]


def test_token_2022_extensions():
    f = by_id(run_token_checks(mint(program=samples.TOKEN_2022, extensions=samples.RISKY_T22_EXTENSIONS)))
    assert f["permanent_delegate"].severity is Severity.CRITICAL
    assert f["transfer_hook"].certainty is Certainty.INFERRED  # hook code is not analyzed
    assert "10.00%" in f["transfer_fee"].explanation  # the higher of old/new fee
    assert f["transfer_fee"].severity is Severity.HIGH
    assert "metadataPointer" in f["other_extensions"].explanation


def test_frozen_by_default_and_non_transferable():
    exts = [{"extension": "defaultAccountState", "state": {"accountState": "frozen"}},
            {"extension": "nonTransferable"}]
    f = by_id(run_token_checks(mint(program=samples.TOKEN_2022, extensions=exts)))
    assert f["default_frozen"].status is Status.DANGER
    assert f["non_transferable"].severity is Severity.CRITICAL


def test_extensions_ignored_for_classic_spl_token():
    f = by_id(run_token_checks(mint(extensions=samples.RISKY_T22_EXTENSIONS)))
    assert "permanent_delegate" not in f


# ---------- holders ----------

SUPPLY = 1_000_000_000_000_000  # raw units in samples.rpc_mint


def _accounts(*rows):
    return [TokenAccount(addr(f"ta-{i}"), owner, int(pct / 100 * SUPPLY)) for i, (owner, pct) in enumerate(rows)]


def test_pools_and_burns_are_excluded():
    accts = _accounts((POOL_RAY, 40), ("1nc1nerator11111111111111111111111111111111", 20),
                      ("5Q544fKrFoe6tsEbD7S8EmxGTJYAKtTVhAW5Q5pge4j1", 10), (WHALE, 3), (DEV, 2))
    rows = holder_rows(mint(), accts, {POOL_RAY})
    assert [r.label for r in rows] == ["pool", "burn", "pool", "wallet", "wallet"]
    f = check_concentration(mint(), rows)
    assert f.status is Status.OK
    assert "5.0%" in f.explanation and "70.0%" in f.explanation


def test_single_whale_is_high():
    rows = holder_rows(mint(), _accounts((WHALE, 12), (DEV, 1)), set())
    f = check_concentration(mint(), rows)
    assert f.status is Status.DANGER and f.severity is Severity.HIGH
    assert f.evidence[0].address == WHALE


def test_same_owner_accounts_are_grouped():
    rows = holder_rows(mint(), _accounts((WHALE, 6), (WHALE, 6)), set())
    assert check_concentration(mint(), rows).severity is Severity.HIGH  # 12% in one wallet


def test_medium_concentration():
    rows = holder_rows(mint(), _accounts(*[(addr(f"w{i}"), 2) for i in range(10)]), set())
    assert check_concentration(mint(), rows).severity is Severity.MEDIUM  # 20% top 10


# ---------- pools ----------

POOLS = parse_dexscreener_pairs(MINT, samples.dex_pairs())


def test_select_pool_prefers_link_then_deepest():
    assert select_pool(POOLS, [POOL_PUMPSWAP])[0].address == POOL_PUMPSWAP
    pool, note = select_pool(POOLS, [addr("other")])
    assert pool.address == POOL_RAY and "did not match" in note
    assert select_pool([], [])[0] is None


def test_pool_depth_levels():
    assert check_pool_depth(POOLS[0]).status is Status.OK  # $84k
    assert check_pool_depth(POOLS[1]).severity is Severity.HIGH  # $9k
    assert check_pool_depth(None).status is Status.DANGER


# ---------- withdrawal rights ----------

def lp(supply, *holders):
    return LpInfo(LP_MINT, supply, [TokenAccount(addr(f"lp-{i}"), o, a) for i, (o, a) in enumerate(holders)])


def test_burned_lp_is_ok():
    f = check_withdrawal_rights(POOLS[0], "Standard", lp(0))
    assert f.status is Status.OK and f.certainty is Certainty.CONFIRMED


def test_one_wallet_holding_most_lp_is_critical():
    f = check_withdrawal_rights(POOLS[0], "Standard", lp(1000, (DEV, 900), (WHALE, 100)))
    assert f.severity is Severity.CRITICAL
    assert "90%" in f.explanation
    assert DEV in [e.address for e in f.evidence]


def test_lp_in_burn_address_is_ignored():
    f = check_withdrawal_rights(POOLS[0], "Standard",
                                lp(1000, ("1nc1nerator11111111111111111111111111111111", 950), (DEV, 50)))
    assert f.status is Status.OK and f.severity is Severity.LOW  # dev has 5%


def test_unsupported_pools_are_unavailable_and_critical_check():
    clmm = check_withdrawal_rights(POOLS[0], "Concentrated", None)
    other = check_withdrawal_rights(POOLS[1], None, None)
    for f in (clmm, other):
        assert f.status is Status.UNKNOWN and f.certainty is Certainty.UNAVAILABLE and f.critical_check


def test_pumpfun_bonding_curve_is_inferred_ok():
    curve = Pool(addr("curve"), "pumpfun", [], MINT, SOL_MINT, "SOL", 20000, 1e8, 30.0)
    f = check_withdrawal_rights(curve, None, None)
    assert f.status is Status.OK and f.certainty is Certainty.INFERRED


# ---------- exit ----------

def test_simulation_round_trip_costs_about_two_fees_in_deep_pool():
    _, back = simulate_round_trip(0.01, 10_000, 1e9, 0.0025)
    assert back == pytest.approx(0.01 * (1 - 0.0025) ** 2, rel=1e-3)


def test_simulation_rejects_bad_inputs():
    with pytest.raises(ValueError):
        simulate_round_trip(1, 0, 100, 0.0025)


def _q(out, impact=1.0):
    return QuoteOutcome(quote=Quote(10**9, out, impact, ["Raydium CPMM"]))


def test_exit_uses_more_cautious_estimate():
    pool = POOLS[0]  # 210.5 SOL / 200M tokens, constant product
    est, f = estimate_exit(0.5, 6, _q(470_000 * 10**6), _q(499_000_000), pool, "Standard", 0.0025)
    assert est.quote_sol_back == pytest.approx(0.499)
    assert est.simulated_sol_back is not None
    assert est.sol_back == min(est.quote_sol_back, est.simulated_sol_back)
    assert "more cautious" in est.method
    assert f.status is Status.OK


@pytest.mark.parametrize("sol_back,severity", [(0.4, Severity.MEDIUM), (0.3, Severity.HIGH), (0.2, Severity.CRITICAL)])
def test_exit_cost_levels(sol_back, severity):
    _, f = estimate_exit(0.5, 6, _q(10**9), _q(int(sol_back * 1e9)), None)
    assert f.severity is severity


def test_no_sell_route_is_critical():
    est, f = estimate_exit(0.5, 6, _q(10**9), QuoteOutcome(no_route=True), POOLS[0], "Standard")
    assert f.severity is Severity.CRITICAL and est.sol_back is None


def test_no_buy_route_is_high():
    est, f = estimate_exit(0.5, 6, QuoteOutcome(no_route=True), QuoteOutcome(), None)
    assert est is None and f.severity is Severity.HIGH


def test_quote_provider_down_is_unknown():
    _, f = estimate_exit(0.5, 6, QuoteOutcome(error="timeout"), QuoteOutcome(), None)
    assert f.status is Status.UNKNOWN and f.critical_check
