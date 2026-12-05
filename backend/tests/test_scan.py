"""End-to-end scan with fake data sources (no network)."""

import asyncio
from dataclasses import dataclass, field

import pytest

from app.domain.constants import SOL_MINT
from app.domain.models import (Certainty, Finding, LpInfo, Overall, Severity, Status, TokenAccount)
from app.domain.rules import overall_result
from app.service import scan
from app.sources.base import Fetched, PoolsData, RaydiumPoolData
from app.sources.parse import (build_token_accounts, parse_dexscreener_pairs, parse_jupiter_quote,
                               parse_mint_account)

from . import samples
from .addrs import DEV, LP_MINT, MINT, POOL_PUMPSWAP, POOL_RAY, WHALE, addr

SUPPLY = 1_000_000_000_000_000


@dataclass
class FakeSources:
    mint_kw: dict = field(default_factory=dict)
    mint_error: str | None = None
    holders: list = field(default_factory=lambda: [(POOL_RAY, 40), (WHALE, 3), (DEV, 2)])
    pairs: list | None = field(default_factory=samples.dex_pairs)
    sell_no_route: bool = False
    sell_back_lamports: int = 497_000_000
    raydium_type: str = "Standard"
    lp_supply: int = 0
    lp_holders: list = field(default_factory=list)
    calls: list = field(default_factory=list)

    async def get_mint(self, mint):
        if self.mint_error:
            return Fetched.fail("Mint account (RPC)", self.mint_error)
        return Fetched.ok("Mint account (RPC)", parse_mint_account(mint, samples.rpc_mint(**self.mint_kw)))

    async def get_largest_holders(self, mint):
        rows = [(addr(f"ta-{i}"), int(pct / 100 * SUPPLY)) for i, (_, pct) in enumerate(self.holders)]
        owners = {addr(f"ta-{i}"): o for i, (o, _) in enumerate(self.holders)}
        return Fetched.ok("Largest holders (RPC)", build_token_accounts(rows, owners))

    async def get_pools(self, mint):
        if self.pairs is None:
            return Fetched.fail("Pools (DexScreener)", "HTTP 503")
        return Fetched.ok("Pools (DexScreener)",
                          PoolsData(parse_dexscreener_pairs(mint, self.pairs), "SAMPLE", "Sample Coin"))

    async def get_quote(self, input_mint, output_mint, amount_raw):
        self.calls.append(("quote", input_mint, output_mint, amount_raw))
        if input_mint == SOL_MINT:
            return Fetched.ok("Buy quote (Jupiter)", parse_jupiter_quote(
                samples.jupiter_quote(input_mint, output_mint, amount_raw, 470_000 * 10**6)))
        if self.sell_no_route:
            return Fetched.fail("Sell quote (Jupiter)", "no route found", no_route=True)
        return Fetched.ok("Sell quote (Jupiter)", parse_jupiter_quote(
            samples.jupiter_quote(input_mint, output_mint, amount_raw, self.sell_back_lamports)))

    async def get_raydium_pool(self, pool_id):
        self.calls.append(("raydium", pool_id))
        return Fetched.ok("Raydium pool (Raydium API)", RaydiumPoolData(self.raydium_type, LP_MINT, 0.0025))

    async def get_lp_info(self, lp_mint):
        self.calls.append(("lp", lp_mint))
        holders = [TokenAccount(addr(f"lp-{i}"), o, a) for i, (o, a) in enumerate(self.lp_holders)]
        return Fetched.ok("LP token (RPC)", LpInfo(lp_mint, self.lp_supply, holders))


def run(sources, **kw):
    return asyncio.run(scan(sources, kw.pop("mint", MINT), kw.pop("sol", 0.5), **kw))


def test_clean_token_is_low_risk():
    src = FakeSources()
    r = run(src)
    assert r.overall is Overall.LOW, r.main_reason
    assert r.token_symbol == "SAMPLE"
    assert r.pool.address == POOL_RAY
    assert r.exit.sol_back is not None and r.exit.round_trip_cost_pct < 10
    # sell quote used the exact token amount from the buy quote
    assert ("quote", MINT, SOL_MINT, 470_000 * 10**6) in src.calls
    assert ("quote", SOL_MINT, MINT, 500_000_000) in src.calls
    assert {s.name for s in r.sources} >= {"Mint account (RPC)", "Buy quote (Jupiter)", "LP token (RPC)"}
    assert all(s.fetched_at for s in r.sources)
    assert r.not_checked  # later-milestone checks are listed, not silently skipped


def test_dev_holding_lp_makes_it_high_and_is_main_reason():
    r = run(FakeSources(lp_supply=1000, lp_holders=[(DEV, 950)]))
    assert r.overall is Overall.HIGH
    assert "LP tokens" in r.main_reason
    assert r.findings[0].id == "withdrawal_rights"  # problems sorted first


def test_active_mint_authority_is_high():
    assert run(FakeSources(mint_kw={"mint_authority": DEV})).overall is Overall.HIGH


def test_no_sell_route_is_high():
    r = run(FakeSources(sell_no_route=True))
    assert r.overall is Overall.HIGH
    assert r.exit.sol_back is None


def test_unsupported_pool_gives_incomplete_scan():
    r = run(FakeSources(raydium_type="Concentrated"))
    assert r.overall is Overall.INCOMPLETE
    assert "Can someone withdraw the liquidity?" in r.main_reason


def test_rpc_down_gives_incomplete_not_low():
    r = run(FakeSources(mint_error="RPC timeout"))
    assert r.overall is Overall.INCOMPLETE
    unknown = [f for f in r.findings if f.certainty is Certainty.UNAVAILABLE]
    assert {"mint_authority", "freeze_authority"} <= {f.id for f in unknown}


def test_pool_link_selects_pool_and_skips_raydium_calls():
    src = FakeSources()
    r = run(src, pool_link=f"https://axiom.trade/meme/{POOL_PUMPSWAP}")
    assert r.pool.address == POOL_PUMPSWAP
    assert not any(c[0] == "raydium" for c in src.calls)
    assert r.overall is Overall.INCOMPLETE  # pumpswap withdrawal rights not supported yet


def test_dexscreener_down_is_reported():
    r = run(FakeSources(pairs=None))
    assert "unavailable" in r.pool_note
    assert any(not s.ok and "503" in s.detail for s in r.sources)


def test_social_link_is_kept_as_context():
    r = run(FakeSources(), social_link="  https://x.com/someone/status/1  ")
    assert r.social_link == "https://x.com/someone/status/1"


@pytest.mark.parametrize("mint,sol", [("not-an-address", 0.5), (SOL_MINT, 0.5), (MINT, 0), (MINT, 5000)])
def test_bad_requests_are_rejected(mint, sol):
    with pytest.raises(ValueError):
        run(FakeSources(), mint=mint, sol=sol)


# ---------- rules on their own ----------

def _f(status, severity, critical=False, title="x"):
    return Finding(title, "token", title, status, severity, Certainty.CONFIRMED, title, critical_check=critical)


def test_critical_outweighs_everything():
    overall, _ = overall_result([_f(Status.DANGER, Severity.CRITICAL), _f(Status.OK, Severity.NONE)])
    assert overall is Overall.HIGH


def test_two_highs_make_high_one_high_is_elevated():
    assert overall_result([_f(Status.DANGER, Severity.HIGH, title="a"),
                           _f(Status.WARNING, Severity.HIGH, title="b")])[0] is Overall.HIGH
    assert overall_result([_f(Status.DANGER, Severity.HIGH)])[0] is Overall.ELEVATED


def test_unknown_critical_check_blocks_low():
    assert overall_result([_f(Status.UNKNOWN, Severity.NONE, critical=True)])[0] is Overall.INCOMPLETE
    assert overall_result([_f(Status.UNKNOWN, Severity.NONE, critical=False)])[0] is Overall.LOW
