"""Explicit rules that turn findings into one overall result.

Order matters; the first rule that matches wins:

1. HIGH        any critical danger (e.g. active mint authority, one wallet can
               pull most liquidity, no sell route), or 2+ high-severity problems
2. INCOMPLETE  a critical check could not be verified (data missing or DEX not
               supported). We never call a token LOW if a key check is unknown.
3. ELEVATED    any high or medium problem
4. LOW         everything checked and nothing serious found

A confirmed critical problem outweighs good holder or volume numbers, so it is
checked first. There is no numeric score yet on purpose: a score should wait
until there are enough past scans to test whether it adds value.
"""

from __future__ import annotations

from .models import Finding, Overall, Severity, Status

_PROBLEM = (Status.DANGER, Status.WARNING)
_RANK = {Severity.CRITICAL: 0, Severity.HIGH: 1, Severity.MEDIUM: 2, Severity.LOW: 3, Severity.NONE: 4}


def _problems(findings: list[Finding], *severities: Severity) -> list[Finding]:
    return [f for f in findings if f.status in _PROBLEM and f.severity in severities]


def overall_result(findings: list[Finding]) -> tuple[Overall, str]:
    critical = [f for f in findings if f.status is Status.DANGER and f.severity is Severity.CRITICAL]
    high = _problems(findings, Severity.HIGH)
    unknown_critical = [f for f in findings if f.critical_check and f.status is Status.UNKNOWN]

    if critical:
        return Overall.HIGH, critical[0].explanation
    if len(high) >= 2:
        return Overall.HIGH, f"{len(high)} high-severity problems: " + "; ".join(f.title for f in high)
    if unknown_critical:
        names = ", ".join(f.title for f in unknown_critical)
        return Overall.INCOMPLETE, f"Incomplete scan. Could not verify: {names}"
    if high or _problems(findings, Severity.MEDIUM):
        top = sorted(high + _problems(findings, Severity.MEDIUM), key=lambda f: _RANK[f.severity])[0]
        return Overall.ELEVATED, top.explanation
    return Overall.LOW, "No serious problems found in the checks this version runs."


def sort_findings(findings: list[Finding]) -> list[Finding]:
    """Problems first (by severity), then unknowns, then passes."""
    status_rank = {Status.DANGER: 0, Status.WARNING: 1, Status.UNKNOWN: 2, Status.OK: 3}
    return sorted(findings, key=lambda f: (status_rank[f.status], _RANK[f.severity]))


NOT_CHECKED_YET = [
    "Whether top holders are linked (shared funding or transfers between wallets)",
    "Whether early or large holders are selling right now",
    "Liquidity withdrawals over time (this scan is one snapshot)",
    "Recent successful sells by ordinary wallets",
]
