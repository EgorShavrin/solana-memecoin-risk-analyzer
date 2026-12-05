"""Checks on the token's own settings: mint/freeze authority and Token-2022
extensions. Every result comes straight from the mint account (confirmed)."""

from __future__ import annotations

from typing import Any

from .constants import TRANSFER_FEE_HIGH_BPS
from .models import Certainty, Evidence, EvidenceKind, Finding, MintInfo, Severity, Status

SOURCE = "Solana RPC (mint account)"


def _ev_mint(mint: MintInfo) -> Evidence:
    return Evidence("Token mint", EvidenceKind.TOKEN, mint.address)


def _ev_acct(label: str, address: str) -> Evidence:
    return Evidence(label, EvidenceKind.ACCOUNT, address)


def _f(id: str, title: str, status: Status, severity: Severity, explanation: str,
       evidence: list[Evidence], critical: bool = False,
       certainty: Certainty = Certainty.CONFIRMED) -> Finding:
    return Finding(id=id, category="token", title=title, status=status, severity=severity,
                   certainty=certainty, explanation=explanation, evidence=evidence,
                   source=SOURCE, critical_check=critical)


def unavailable_token_findings(reason: str) -> list[Finding]:
    """Used when the mint account can't be read: the scan must say so."""
    text = f"Could not read the token's settings: {reason}"
    return [
        Finding("mint_authority", "token", "Can someone create more supply?", Status.UNKNOWN,
                Severity.NONE, Certainty.UNAVAILABLE, text, [], SOURCE, critical_check=True),
        Finding("freeze_authority", "token", "Can holders be blocked from transferring?", Status.UNKNOWN,
                Severity.NONE, Certainty.UNAVAILABLE, text, [], SOURCE, critical_check=True),
    ]


def check_mint_authority(mint: MintInfo) -> Finding:
    if mint.mint_authority:
        return _f("mint_authority", "Can someone create more supply?", Status.DANGER, Severity.CRITICAL,
                  "Mint authority is active. This address can create new tokens at any time, "
                  "which would dilute every holder.",
                  [_ev_mint(mint), _ev_acct("Mint authority", mint.mint_authority)], critical=True)
    return _f("mint_authority", "Can someone create more supply?", Status.OK, Severity.NONE,
              "Mint authority is disabled. No one can create more tokens.", [_ev_mint(mint)], critical=True)


def check_freeze_authority(mint: MintInfo) -> Finding:
    if mint.freeze_authority:
        return _f("freeze_authority", "Can holders be blocked from transferring?", Status.DANGER, Severity.CRITICAL,
                  "Freeze authority is active. This address can freeze any holder's token account, "
                  "so you might not be able to sell.",
                  [_ev_mint(mint), _ev_acct("Freeze authority", mint.freeze_authority)], critical=True)
    return _f("freeze_authority", "Can holders be blocked from transferring?", Status.OK, Severity.NONE,
              "Freeze authority is disabled. No one can freeze token accounts.", [_ev_mint(mint)], critical=True)


def _ext(mint: MintInfo, name: str) -> dict[str, Any] | None:
    for ext in mint.extensions:
        if ext.get("extension") == name:
            return ext.get("state") or {}
    return None


def check_token_2022_extensions(mint: MintInfo) -> list[Finding]:
    if mint.program != "token-2022":
        return []
    findings: list[Finding] = []
    ev = [_ev_mint(mint)]

    if (state := _ext(mint, "permanentDelegate")) is not None and state.get("delegate"):
        findings.append(_f("permanent_delegate", "Permanent delegate", Status.DANGER, Severity.CRITICAL,
                           "A permanent delegate is set. It can move or burn tokens from any holder's account.",
                           ev + [_ev_acct("Permanent delegate", state["delegate"])], critical=True))

    if (state := _ext(mint, "transferHook")) is not None and state.get("programId"):
        findings.append(_f("transfer_hook", "Transfer hook", Status.WARNING, Severity.HIGH,
                           "Every transfer runs a custom program. It could block or tax sells. "
                           "This app does not analyze what the hook program does.",
                           ev + [_ev_acct("Hook program", state["programId"])],
                           certainty=Certainty.INFERRED))

    if (state := _ext(mint, "transferFeeConfig")) is not None:
        newer = state.get("newerTransferFee") or {}
        older = state.get("olderTransferFee") or {}
        bps = max(int(newer.get("transferFeeBasisPoints", 0)), int(older.get("transferFeeBasisPoints", 0)))
        authority = state.get("transferFeeConfigAuthority")
        if bps > 0 or authority:
            severity = Severity.HIGH if bps >= TRANSFER_FEE_HIGH_BPS or authority else Severity.MEDIUM
            text = f"Each transfer pays a {bps / 100:.2f}% fee to the token's fee account."
            if authority:
                text += " An authority can still change this fee."
            evidence = ev + ([_ev_acct("Fee authority", authority)] if authority else [])
            findings.append(_f("transfer_fee", "Transfer fee", Status.WARNING, severity, text, evidence))

    if (state := _ext(mint, "defaultAccountState")) is not None and state.get("accountState") == "frozen":
        findings.append(_f("default_frozen", "New accounts start frozen", Status.DANGER, Severity.CRITICAL,
                           "New token accounts are frozen by default. Buyers may be unable to move "
                           "their tokens until someone unfreezes them.", ev, critical=True))

    if _ext(mint, "nonTransferable") is not None:
        findings.append(_f("non_transferable", "Non-transferable token", Status.DANGER, Severity.CRITICAL,
                           "This token can't be transferred, so it can't be sold.", ev, critical=True))

    if (state := _ext(mint, "pausableConfig")) is not None:
        if state.get("paused"):
            findings.append(_f("paused", "Transfers paused", Status.DANGER, Severity.CRITICAL,
                               "Transfers are paused right now.", ev, critical=True))
        elif state.get("authority"):
            findings.append(_f("pausable", "Transfers can be paused", Status.WARNING, Severity.HIGH,
                               "An authority can pause all transfers at any time.",
                               ev + [_ev_acct("Pause authority", state["authority"])]))

    known = {"permanentDelegate", "transferHook", "transferFeeConfig", "defaultAccountState",
             "nonTransferable", "pausableConfig"}
    others = sorted({e.get("extension", "?") for e in mint.extensions} - known)
    if others:
        findings.append(_f("other_extensions", "Other Token-2022 extensions", Status.OK, Severity.LOW,
                           "Also has: " + ", ".join(others) + ". These are usually harmless and are not scored.", ev))
    return findings


def run_token_checks(mint: MintInfo) -> list[Finding]:
    return [check_mint_authority(mint), check_freeze_authority(mint), *check_token_2022_extensions(mint)]
