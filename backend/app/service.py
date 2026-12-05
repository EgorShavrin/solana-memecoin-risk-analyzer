"""Runs one scan: fetch the current state from every source (in parallel where
possible), run the checks, and build the report. Contains no HTTP code and no
risk logic of its own."""

from __future__ import annotations

import asyncio

from app.domain.address import addresses_in_link, is_valid_address
from app.domain.constants import LAMPORTS_PER_SOL, SOL_MINT
from app.domain.exit import QuoteOutcome, estimate_exit
from app.domain.holders import check_concentration, holder_rows
from app.domain.liquidity import check_pool_depth, check_withdrawal_rights, select_pool
from app.domain.models import Certainty, Finding, Report, Severity, SourceStatus, Status
from app.domain.rules import NOT_CHECKED_YET, overall_result, sort_findings
from app.domain.token_checks import run_token_checks, unavailable_token_findings
from app.sources.base import Fetched, ScanSources, now_iso

MAX_SOL = 1_000.0


def validate_request(mint: str, sol_amount: float) -> None:
    if not is_valid_address(mint):
        raise ValueError("That is not a valid Solana address.")
    if mint == SOL_MINT:
        raise ValueError("That is the wrapped SOL mint. Paste the memecoin's mint address.")
    if not 0 < sol_amount <= MAX_SOL:
        raise ValueError(f"Buy size must be more than 0 and at most {MAX_SOL:g} SOL.")


def _outcome(f: Fetched) -> QuoteOutcome:
    if f.data is not None:
        return QuoteOutcome(quote=f.data)
    return QuoteOutcome(no_route=f.no_route, error=None if f.no_route else f.status.detail)


async def scan(sources: ScanSources, mint: str, sol_amount: float,
               pool_link: str | None = None, social_link: str | None = None) -> Report:
    mint = mint.strip()
    validate_request(mint, sol_amount)
    statuses: list[SourceStatus] = []
    lamports = round(sol_amount * LAMPORTS_PER_SOL)

    # Round 1: everything that only needs the mint address.
    mint_r, holders_r, pools_r, buy_r = await asyncio.gather(
        sources.get_mint(mint),
        sources.get_largest_holders(mint),
        sources.get_pools(mint),
        sources.get_quote(SOL_MINT, mint, lamports),
    )
    statuses += [mint_r.status, holders_r.status, pools_r.status, buy_r.status]

    pools = pools_r.data.pools if pools_r.data else []
    link_addresses = addresses_in_link(pool_link) if pool_link else []
    pool, pool_note = select_pool(pools, link_addresses)
    if pools_r.data is None:
        pool_note = f"Pool data unavailable: {pools_r.status.detail}"

    # Round 2: sell quote (needs the buy amount) and Raydium pool details.
    sell_task = (sources.get_quote(mint, SOL_MINT, buy_r.data.out_amount_raw)
                 if buy_r.data else None)
    ray_task = sources.get_raydium_pool(pool.address) if pool and pool.dex == "raydium" else None
    sell_r, ray_r = await asyncio.gather(_maybe(sell_task), _maybe(ray_task))
    for r in (sell_r, ray_r):
        if r is not None:
            statuses.append(r.status)

    # Round 3: LP token holders (Raydium Standard pools only).
    ray = ray_r.data if ray_r else None
    lp_r = None
    if ray and ray.pool_type == "Standard" and ray.lp_mint:
        lp_r = await sources.get_lp_info(ray.lp_mint)
        statuses.append(lp_r.status)

    # ---- checks ----
    findings: list[Finding] = []

    mint_info = mint_r.data
    findings += run_token_checks(mint_info) if mint_info else unavailable_token_findings(mint_r.status.detail)

    rows = []
    if mint_info and holders_r.data is not None:
        rows = holder_rows(mint_info, holders_r.data, {p.address for p in pools})
        findings.append(check_concentration(mint_info, rows))
    else:
        detail = holders_r.status.detail if holders_r.data is None else mint_r.status.detail
        findings.append(check_concentration_unavailable(detail))

    findings.append(check_pool_depth(pool) if pools_r.data is not None else _pools_unavailable(pools_r))

    withdraw_error = None
    if ray_r is not None and ray_r.data is None:
        withdraw_error = ray_r.status.detail
    elif lp_r is not None and lp_r.data is None:
        withdraw_error = lp_r.status.detail
    findings.append(check_withdrawal_rights(pool, ray.pool_type if ray else None,
                                            lp_r.data if lp_r else None, withdraw_error))

    sell_outcome = _outcome(sell_r) if sell_r else QuoteOutcome(error="no buy quote")
    exit_estimate, exit_finding = estimate_exit(
        sol_amount, mint_info.decimals if mint_info else None, _outcome(buy_r), sell_outcome,
        pool, ray.pool_type if ray else None, ray.fee_rate if ray else None,
    )
    findings.append(exit_finding)

    overall, reason = overall_result(findings)
    symbol = pools_r.data.symbol if pools_r.data else None
    name = pools_r.data.name if pools_r.data else None
    return Report(
        mint=mint, token_symbol=symbol, token_name=name, overall=overall, main_reason=reason,
        findings=sort_findings(findings), holders=rows, exit=exit_estimate, pool=pool,
        pool_note=pool_note, sources=statuses, not_checked=list(NOT_CHECKED_YET),
        social_link=(social_link or "").strip() or None, generated_at=now_iso(),
    )


async def _maybe(task):
    return await task if task is not None else None


def check_concentration_unavailable(detail: str) -> Finding:
    return Finding("holder_concentration", "holders", "Can a few wallets dump a large share?",
                   Status.UNKNOWN, Severity.NONE, Certainty.UNAVAILABLE,
                   f"Could not read the largest holders: {detail}", [], "Solana RPC")


def _pools_unavailable(pools_r: Fetched) -> Finding:
    return Finding("pool_depth", "liquidity", "How deep is the main pool?", Status.UNKNOWN,
                   Severity.NONE, Certainty.UNAVAILABLE,
                   f"Could not load pool data: {pools_r.status.detail}", [], "DexScreener")
