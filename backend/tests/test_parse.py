import pytest

from app.domain.address import addresses_in_link, is_valid_address
from app.domain.constants import SOL_MINT
from app.sources.parse import (parse_dexscreener_pairs, parse_jupiter_quote, parse_largest_accounts,
                               parse_mint_account, parse_raydium_pool, parse_token_account_owners,
                               token_identity)

from . import samples
from .addrs import DEV, LP_MINT, MINT, POOL_PUMPSWAP, POOL_RAY, WHALE, addr


# ---------- addresses ----------

def test_valid_addresses():
    assert is_valid_address(SOL_MINT)
    assert is_valid_address(MINT)


@pytest.mark.parametrize("bad", ["", "abc", "0" * 44, "O" * 44, MINT + "x", "I" + MINT[1:]])
def test_invalid_addresses(bad):
    assert not is_valid_address(bad)


def test_addresses_in_axiom_style_link():
    assert addresses_in_link(f"https://axiom.trade/meme/{POOL_RAY}") == [POOL_RAY]
    assert addresses_in_link(f"https://x.com/someone?pair={POOL_RAY}&ref=abc") == [POOL_RAY]
    assert addresses_in_link("https://axiom.trade/discover") == []


# ---------- RPC ----------

def test_parse_spl_mint():
    m = parse_mint_account(MINT, samples.rpc_mint(mint_authority=DEV))
    assert m.program == "spl-token"
    assert m.mint_authority == DEV and m.freeze_authority is None
    assert m.decimals == 6 and m.supply == pytest.approx(1_000_000_000)


def test_parse_token_2022_mint_with_extensions():
    m = parse_mint_account(MINT, samples.rpc_mint(program=samples.TOKEN_2022,
                                                  extensions=samples.RISKY_T22_EXTENSIONS))
    assert m.program == "token-2022"
    assert {e["extension"] for e in m.extensions} >= {"transferFeeConfig", "permanentDelegate"}


def test_parse_mint_rejects_missing_and_non_mint():
    with pytest.raises(ValueError, match="not found"):
        parse_mint_account(MINT, None)
    with pytest.raises(ValueError, match="not a token mint"):
        parse_mint_account(MINT, samples.token_account(DEV))


def test_parse_holders_and_owners():
    accounts = [addr("ta1"), addr("ta2")]
    largest = parse_largest_accounts(samples.largest_accounts([(accounts[0], 500), (accounts[1], 100)]))
    assert largest == [(accounts[0], 500), (accounts[1], 100)]
    owners = parse_token_account_owners(accounts, [samples.token_account(WHALE), None])
    assert owners == {accounts[0]: WHALE}


# ---------- DexScreener ----------

def test_parse_pairs_filters_chain_and_sorts_by_liquidity():
    pools = parse_dexscreener_pairs(MINT, samples.dex_pairs())
    assert [p.address for p in pools] == [POOL_RAY, POOL_PUMPSWAP]
    ray = pools[0]
    assert ray.dex == "raydium" and ray.quote_mint == SOL_MINT
    assert ray.base_reserve == 200_000_000 and ray.quote_reserve == pytest.approx(210.5)


def test_parse_pairs_flips_when_token_is_quote_side():
    pair = samples.dex_pairs()[0]
    pair["baseToken"], pair["quoteToken"] = pair["quoteToken"], pair["baseToken"]
    pair["liquidity"] = {"usd": 1, "base": 210.5, "quote": 200_000_000}
    pool = parse_dexscreener_pairs(MINT, [pair])[0]
    assert pool.base_reserve == 200_000_000 and pool.quote_reserve == pytest.approx(210.5)
    assert pool.quote_mint == SOL_MINT


def test_token_identity():
    assert token_identity(MINT, samples.dex_pairs()) == ("SAMPLE", "Sample Coin")
    assert token_identity(MINT, []) == (None, None)


# ---------- Jupiter ----------

def test_parse_jupiter_quote():
    q = parse_jupiter_quote(samples.jupiter_quote(SOL_MINT, MINT, 500_000_000, 470_000_000_000))
    assert q.out_amount_raw == 470_000_000_000
    assert q.price_impact_pct == pytest.approx(1.23)
    assert q.route_labels == ["Raydium CPMM"]


def test_parse_jupiter_no_route():
    with pytest.raises(ValueError, match="route"):
        parse_jupiter_quote(samples.JUPITER_NO_ROUTE)


# ---------- Raydium ----------

@pytest.mark.parametrize("lp_as_object", [True, False])
def test_parse_raydium_pool_lp_mint_both_shapes(lp_as_object):
    pool_type, lp, fee = parse_raydium_pool(samples.raydium_pool(lp_as_object=lp_as_object))
    assert pool_type == "Standard" and lp == LP_MINT and fee == 0.0025


def test_parse_raydium_pool_not_found():
    with pytest.raises(ValueError):
        parse_raydium_pool({"success": True, "data": [None]})
