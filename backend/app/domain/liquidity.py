"""Pool selection, pool depth, and who can withdraw the liquidity.

Withdrawal rights depend on the DEX design:
- Raydium "Standard" pools (AMM v4, CPMM) issue LP tokens. Whoever holds LP
  tokens can withdraw that share of the pool. If the LP supply is 0, all LP
  was burned and the liquidity can't be pulled.
- pump.fun bonding curves hold liquidity in the program itself; there are no
  LP tokens to withdraw (inferred from the protocol design).
- Other pools (concentrated liquidity, other DEXes) are not supported yet, so
  the check is reported as unavailable and the scan is marked incomplete.
"""

from __future__ import annotations

from collections import defaultdict

from .constants import (BURN_OWNERS, LP_WALLET_CRITICAL_PCT, LP_WALLET_HIGH_PCT,
                        THIN_POOL_HIGH_USD, THIN_POOL_MEDIUM_USD)
from .models import Certainty, Evidence, EvidenceKind, Finding, LpInfo, Pool, Severity, Status

WITHDRAW_TITLE = "Can someone withdraw the liquidity?"


def select_pool(pools: list[Pool], link_addresses: list[str]) -> tuple[Pool | None, str]:
    """Use the pool from the user's link if it matches; otherwise the deepest pool."""
    if not pools:
        return None, "No trading pools were found for this token."
    by_address = {p.address: p for p in pools}
    for address in link_addresses:
        if address in by_address:
            return by_address[address], "Using the pool from your link."
    deepest = pools[0]
    if link_addresses:
        return deepest, "Your link did not match a pool for this token, so the deepest pool is used."
    return deepest, f"Using the deepest of {len(pools)} pool(s)."


def _pool_ev(pool: Pool) -> Evidence:
    return Evidence(f"{pool.dex} pool", EvidenceKind.POOL, pool.address)


def check_pool_depth(pool: Pool | None) -> Finding:
    title = "How deep is the main pool?"
    source = "DexScreener"
    if pool is None:
        return Finding("pool_depth", "liquidity", title, Status.DANGER, Severity.HIGH, Certainty.CONFIRMED,
                       "No trading pool was found, so there may be nowhere to sell.", [], source)
    if pool.liquidity_usd is None:
        return Finding("pool_depth", "liquidity", title, Status.UNKNOWN, Severity.NONE, Certainty.UNAVAILABLE,
                       "The pool's liquidity is not reported.", [_pool_ev(pool)], source)
    usd = pool.liquidity_usd
    reserve = (f" ({pool.quote_reserve:,.2f} {pool.quote_symbol} on the other side)"
               if pool.quote_reserve is not None else "")
    text = f"The {pool.dex} pool holds about ${usd:,.0f} of liquidity{reserve}."
    if usd < THIN_POOL_HIGH_USD:
        return Finding("pool_depth", "liquidity", title, Status.DANGER, Severity.HIGH, Certainty.CONFIRMED,
                       text + " That is very thin: small sells move the price a lot.", [_pool_ev(pool)], source)
    if usd < THIN_POOL_MEDIUM_USD:
        return Finding("pool_depth", "liquidity", title, Status.WARNING, Severity.MEDIUM, Certainty.CONFIRMED,
                       text + " That is thin.", [_pool_ev(pool)], source)
    return Finding("pool_depth", "liquidity", title, Status.OK, Severity.NONE, Certainty.CONFIRMED,
                   text, [_pool_ev(pool)], source)


def _unavailable(pool: Pool | None, reason: str) -> Finding:
    evidence = [_pool_ev(pool)] if pool else []
    return Finding("withdrawal_rights", "liquidity", WITHDRAW_TITLE, Status.UNKNOWN, Severity.NONE,
                   Certainty.UNAVAILABLE, reason, evidence, "—", critical_check=True)


def check_withdrawal_rights(pool: Pool | None, raydium_type: str | None, lp: LpInfo | None,
                            error: str | None = None) -> Finding:
    if pool is None:
        return _unavailable(None, "No pool to check.")
    if error:
        return _unavailable(pool, f"Could not check who controls the liquidity: {error}")

    if pool.dex == "pumpfun":
        return Finding("withdrawal_rights", "liquidity", WITHDRAW_TITLE, Status.OK, Severity.NONE,
                       Certainty.INFERRED,
                       "The token still trades on the pump.fun bonding curve. That liquidity is held by "
                       "the pump.fun program, and there are no LP tokens anyone can redeem.",
                       [_pool_ev(pool)], "Protocol design", critical_check=True)

    if pool.dex != "raydium":
        return _unavailable(pool, f"Withdrawal-rights checks for {pool.dex} pools are not supported yet "
                                  "(this version supports Raydium AMM v4 and CPMM).")
    if raydium_type != "Standard" or lp is None:
        return _unavailable(pool, "This Raydium pool uses individual liquidity positions (CLMM), "
                                  "which this version can't decode yet.")

    evidence = [_pool_ev(pool), Evidence("LP token mint", EvidenceKind.TOKEN, lp.lp_mint)]
    source = "Raydium API + Solana RPC (LP token)"

    if lp.supply_raw == 0:
        return Finding("withdrawal_rights", "liquidity", WITHDRAW_TITLE, Status.OK, Severity.NONE,
                       Certainty.CONFIRMED,
                       "All LP tokens have been burned (LP supply is 0). No one can remove this "
                       "liquidity by redeeming LP tokens.", evidence, source, critical_check=True)

    by_owner: dict[str, int] = defaultdict(int)
    for h in lp.holders:
        if h.owner and h.owner not in BURN_OWNERS:
            by_owner[h.owner] += h.amount_raw
    if not by_owner:
        return Finding("withdrawal_rights", "liquidity", WITHDRAW_TITLE, Status.OK, Severity.NONE,
                       Certainty.CONFIRMED, "The remaining LP tokens sit in burn addresses.",
                       evidence, source, critical_check=True)

    owner, amount = max(by_owner.items(), key=lambda kv: kv[1])
    pct = amount / lp.supply_raw * 100
    evidence.append(Evidence(f"Top LP holder ({pct:.0f}%)", EvidenceKind.ACCOUNT, owner))
    lock_note = (" This app can't tell if that address is a liquidity-lock contract; "
                 "if it is, the liquidity may be locked.")

    if pct >= LP_WALLET_CRITICAL_PCT:
        return Finding("withdrawal_rights", "liquidity", WITHDRAW_TITLE, Status.DANGER, Severity.CRITICAL,
                       Certainty.CONFIRMED,
                       f"One address holds {pct:.0f}% of the LP tokens and can withdraw that share of the "
                       "pool's liquidity at any time." + lock_note, evidence, source, critical_check=True)
    if pct >= LP_WALLET_HIGH_PCT:
        return Finding("withdrawal_rights", "liquidity", WITHDRAW_TITLE, Status.WARNING, Severity.HIGH,
                       Certainty.CONFIRMED,
                       f"One address holds {pct:.0f}% of the LP tokens and can withdraw that share."
                       + lock_note, evidence, source, critical_check=True)
    return Finding("withdrawal_rights", "liquidity", WITHDRAW_TITLE, Status.OK, Severity.LOW,
                   Certainty.CONFIRMED,
                   f"LP tokens are spread out; the largest holder has {pct:.0f}%.",
                   evidence, source, critical_check=True)
