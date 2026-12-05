"""Turn raw JSON from each data source into domain objects.

These are pure functions (no network), so they are tested with recorded
responses in tests/fixtures. Each one raises ValueError on data it can't use.
"""

from __future__ import annotations

from typing import Any

from app.domain.constants import SOL_MINT, SPL_TOKEN_PROGRAM, TOKEN_2022_PROGRAM
from app.domain.models import LpInfo, MintInfo, Pool, Quote, TokenAccount


# ---------- Solana JSON-RPC (encoding=jsonParsed) ----------

def parse_mint_account(address: str, value: dict[str, Any] | None) -> MintInfo:
    """`value` is result.value from getAccountInfo with jsonParsed encoding."""
    if value is None:
        raise ValueError("account not found")
    owner = value.get("owner")
    data = value.get("data")
    if not isinstance(data, dict) or data.get("parsed", {}).get("type") != "mint":
        raise ValueError("address is not a token mint")
    info = data["parsed"]["info"]
    program = {SPL_TOKEN_PROGRAM: "spl-token", TOKEN_2022_PROGRAM: "token-2022"}.get(owner, "unknown")
    return MintInfo(
        address=address,
        program=program,
        decimals=int(info["decimals"]),
        supply_raw=int(info["supply"]),
        mint_authority=info.get("mintAuthority"),
        freeze_authority=info.get("freezeAuthority"),
        extensions=list(info.get("extensions") or []),
    )


def parse_largest_accounts(value: list[dict[str, Any]]) -> list[tuple[str, int]]:
    """result.value from getTokenLargestAccounts -> [(token_account, raw_amount)]."""
    return [(row["address"], int(row["amount"])) for row in value]


def parse_token_account_owners(addresses: list[str], values: list[dict[str, Any] | None]) -> dict[str, str]:
    """result.value from getMultipleAccounts (jsonParsed) -> {token_account: owner}."""
    owners: dict[str, str] = {}
    for address, value in zip(addresses, values):
        try:
            owners[address] = value["data"]["parsed"]["info"]["owner"]  # type: ignore[index]
        except (TypeError, KeyError):
            continue
    return owners


def build_token_accounts(largest: list[tuple[str, int]], owners: dict[str, str]) -> list[TokenAccount]:
    return [TokenAccount(address=a, owner=owners.get(a), amount_raw=amt) for a, amt in largest]


# ---------- DexScreener ----------

def _float(value: Any) -> float | None:
    try:
        return None if value is None else float(value)
    except (TypeError, ValueError):
        return None


def parse_dexscreener_pairs(mint: str, pairs: list[dict[str, Any]] | None) -> list[Pool]:
    """/token-pairs/v1/solana/{mint} -> pools that trade this mint, biggest first.
    Pools are normalized so `base_mint` is always the scanned token."""
    pools: list[Pool] = []
    for p in pairs or []:
        if p.get("chainId") != "solana":
            continue
        base = p.get("baseToken") or {}
        quote = p.get("quoteToken") or {}
        liq = p.get("liquidity") or {}
        if base.get("address") == mint:
            other, base_res, quote_res = quote, _float(liq.get("base")), _float(liq.get("quote"))
        elif quote.get("address") == mint:
            other, base_res, quote_res = base, _float(liq.get("quote")), _float(liq.get("base"))
        else:
            continue
        pools.append(Pool(
            address=p["pairAddress"],
            dex=str(p.get("dexId", "unknown")),
            labels=list(p.get("labels") or []),
            base_mint=mint,
            quote_mint=other.get("address", ""),
            quote_symbol=other.get("symbol", ""),
            liquidity_usd=_float(liq.get("usd")),
            base_reserve=base_res,
            quote_reserve=quote_res,
            url=p.get("url", ""),
        ))
    pools.sort(key=lambda pool: pool.liquidity_usd or 0.0, reverse=True)
    return pools


def token_identity(mint: str, pairs: list[dict[str, Any]] | None) -> tuple[str | None, str | None]:
    """(symbol, name) of the scanned token, if DexScreener knows it."""
    for p in pairs or []:
        for side in ("baseToken", "quoteToken"):
            token = p.get(side) or {}
            if token.get("address") == mint:
                return token.get("symbol"), token.get("name")
    return None, None


# ---------- Jupiter quote ----------

def parse_jupiter_quote(body: dict[str, Any]) -> Quote:
    if "outAmount" not in body:
        raise ValueError(body.get("error") or "no route found")
    out = int(body["outAmount"])
    if out <= 0:
        raise ValueError("route returns zero output")
    labels = []
    for step in body.get("routePlan") or []:
        label = (step.get("swapInfo") or {}).get("label")
        if label and label not in labels:
            labels.append(label)
    return Quote(
        in_amount_raw=int(body["inAmount"]),
        out_amount_raw=out,
        price_impact_pct=_pct_from_fraction(body.get("priceImpactPct")),
        route_labels=labels,
    )


def _pct_from_fraction(value: Any) -> float | None:
    """Jupiter sends price impact as a fraction string, e.g. "0.0123" = 1.23%."""
    number = _float(value)
    return None if number is None else number * 100


# ---------- Raydium API v3 ----------

def parse_raydium_pool(body: dict[str, Any]) -> tuple[str, str | None, float | None]:
    """/pools/info/ids -> (pool type, LP mint, fee rate). Type is "Standard"
    (AMM v4 / CPMM, uses LP tokens) or "Concentrated" (CLMM, uses positions)."""
    data = [d for d in (body.get("data") or []) if d]
    if not body.get("success") or not data:
        raise ValueError("pool not found in Raydium API")
    pool = data[0]
    lp = pool.get("lpMint")
    lp_mint = lp.get("address") if isinstance(lp, dict) else lp
    return str(pool.get("type", "")), lp_mint, _float(pool.get("feeRate"))


def build_lp_info(lp_mint: str, supply_raw: int, holders: list[TokenAccount]) -> LpInfo:
    return LpInfo(lp_mint=lp_mint, supply_raw=supply_raw, holders=holders)


__all__ = [
    "SOL_MINT", "parse_mint_account", "parse_largest_accounts", "parse_token_account_owners",
    "build_token_accounts", "parse_dexscreener_pairs", "token_identity", "parse_jupiter_quote",
    "parse_raydium_pool", "build_lp_info",
]
