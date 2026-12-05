"""Holder concentration: how much supply a few wallets could dump.

Pool vaults and burn accounts are removed first, because those tokens can't be
sold by a person. Balances are confirmed on-chain; whether an unlabeled owner
is a person or an unknown program is not, so the finding says so.
"""

from __future__ import annotations

from collections import defaultdict

from .constants import (BURN_OWNERS, KNOWN_POOL_AUTHORITIES, TOP10_HIGH_PCT,
                        TOP10_MEDIUM_PCT, TOP_WALLET_HIGH_PCT)
from .models import (Certainty, Evidence, EvidenceKind, Finding, HolderRow, MintInfo,
                     Severity, Status, TokenAccount)

SOURCE = "Solana RPC (largest token accounts)"


def label_owner(owner: str | None, pool_addresses: set[str]) -> str:
    if owner is None:
        return "unknown"
    if owner in BURN_OWNERS:
        return "burn"
    if owner in pool_addresses:
        return "pool"
    if owner in KNOWN_POOL_AUTHORITIES:
        return "pool"
    return "wallet"


def holder_rows(mint: MintInfo, accounts: list[TokenAccount], pool_addresses: set[str]) -> list[HolderRow]:
    if mint.supply_raw <= 0:
        return []
    return [
        HolderRow(owner=a.owner or "unknown", token_account=a.address,
                  pct_of_supply=a.amount_raw / mint.supply_raw * 100,
                  label=label_owner(a.owner, pool_addresses))
        for a in accounts
    ]


def check_concentration(mint: MintInfo, rows: list[HolderRow]) -> Finding:
    title = "Can a few wallets dump a large share?"
    if mint.supply_raw <= 0 or not rows:
        return Finding("holder_concentration", "holders", title, Status.UNKNOWN, Severity.NONE,
                       Certainty.UNAVAILABLE, "Could not read the largest holders.", [], SOURCE)

    # One wallet can own several token accounts: group by owner.
    by_owner: dict[str, float] = defaultdict(float)
    for r in rows:
        if r.label in ("wallet", "unknown"):
            by_owner[r.owner] += r.pct_of_supply
    ranked = sorted(by_owner.items(), key=lambda kv: kv[1], reverse=True)
    top10 = sum(pct for _, pct in ranked[:10])
    top_pct = ranked[0][1] if ranked else 0.0
    excluded = sum(r.pct_of_supply for r in rows if r.label in ("pool", "burn"))

    evidence = [Evidence(f"Holder #{i + 1} ({pct:.1f}%)", EvidenceKind.ACCOUNT, owner)
                for i, (owner, pct) in enumerate(ranked[:5])]
    base = (f"The top 10 wallets hold {top10:.1f}% of supply, after excluding {excluded:.1f}% "
            f"in identified pool and burn accounts. The largest wallet holds {top_pct:.1f}%.")
    caveat = (" Based on the 20 largest token accounts; an unknown program account may be counted "
              "as a wallet.")

    if top_pct >= TOP_WALLET_HIGH_PCT or top10 >= TOP10_HIGH_PCT:
        status, severity = Status.DANGER, Severity.HIGH
    elif top10 >= TOP10_MEDIUM_PCT:
        status, severity = Status.WARNING, Severity.MEDIUM
    else:
        status, severity = Status.OK, Severity.NONE
    return Finding("holder_concentration", "holders", title, status, severity, Certainty.CONFIRMED,
                   base + caveat, evidence, SOURCE)
