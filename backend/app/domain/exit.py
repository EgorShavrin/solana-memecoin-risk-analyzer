"""What it would cost to get in and back out at the user's trade size.

1. Buy quote: SOL -> token for the amount entered.
2. Sell quote: the quoted token amount -> SOL.
3. If the main pool is a constant-product SOL pool with known reserves, also
   simulate the buy and then the sell on the pool, so the sell sees the price
   the buy created. Two independent quotes against the same snapshot are not a
   real round trip, so the report uses the more cautious of the two results.
"""

from __future__ import annotations

from dataclasses import dataclass

from .constants import (EXIT_CRITICAL_PCT, EXIT_HIGH_PCT, EXIT_MEDIUM_PCT,
                        LAMPORTS_PER_SOL, SOL_MINT)
from .models import Certainty, Evidence, EvidenceKind, ExitEstimate, Finding, Pool, Quote, Severity, Status

TITLE = "Can you exit at your trade size?"
SOURCE = "Jupiter quotes + pool simulation"
FEES_NOTE = ("Includes DEX trading fees in the route. Does not include Solana network or priority "
             "fees, Token-2022 transfer fees, or extra slippage when the trade actually runs.")
CONSTANT_PRODUCT_DEXES = {"raydium", "pumpswap"}
DEFAULT_FEE_RATE = 0.0025


@dataclass(frozen=True)
class QuoteOutcome:
    quote: Quote | None = None
    no_route: bool = False  # the provider answered: there is no route
    error: str | None = None  # the provider could not be reached / bad data


def simulate_round_trip(sol_in: float, sol_reserve: float, token_reserve: float,
                        fee_rate: float) -> tuple[float, float]:
    """Constant-product (x*y=k) buy then sell. Returns (tokens_out, sol_back)."""
    if sol_in <= 0 or sol_reserve <= 0 or token_reserve <= 0 or not 0 <= fee_rate < 1:
        raise ValueError("invalid simulation inputs")
    x = sol_in * (1 - fee_rate)
    tokens_out = token_reserve * x / (sol_reserve + x)
    sol_after = sol_reserve + sol_in
    token_after = token_reserve - tokens_out
    t = tokens_out * (1 - fee_rate)
    sol_back = sol_after * t / (token_after + t)
    return tokens_out, sol_back


def _can_simulate(pool: Pool | None, raydium_type: str | None) -> bool:
    if pool is None or pool.quote_mint != SOL_MINT:
        return False
    if not (pool.base_reserve and pool.quote_reserve):
        return False
    if pool.dex == "raydium":
        return raydium_type == "Standard"
    return pool.dex in CONSTANT_PRODUCT_DEXES


def _finding(status: Status, severity: Severity, certainty: Certainty, text: str,
             pool: Pool | None) -> Finding:
    evidence = [Evidence(f"{pool.dex} pool", EvidenceKind.POOL, pool.address)] if pool else []
    return Finding("exit", "exit", TITLE, status, severity, certainty, text, evidence, SOURCE,
                   critical_check=True)


def estimate_exit(sol_in: float, decimals: int | None, buy: QuoteOutcome, sell: QuoteOutcome,
                  pool: Pool | None, raydium_type: str | None = None,
                  fee_rate: float | None = None) -> tuple[ExitEstimate | None, Finding]:
    if buy.error and not buy.quote:
        return None, _finding(Status.UNKNOWN, Severity.NONE, Certainty.UNAVAILABLE,
                              f"Could not get a buy quote: {buy.error}", pool)
    if buy.no_route or buy.quote is None:
        return None, _finding(Status.DANGER, Severity.HIGH, Certainty.CONFIRMED,
                              f"No route was found to buy this token with {sol_in:g} SOL.", pool)

    tokens_out = buy.quote.out_amount_raw / 10**decimals if decimals is not None else None

    quote_back: float | None = None
    if sell.quote:
        quote_back = sell.quote.out_amount_raw / LAMPORTS_PER_SOL

    sim_back: float | None = None
    if _can_simulate(pool, raydium_type):
        assert pool is not None and pool.quote_reserve and pool.base_reserve
        try:
            _, sim_back = simulate_round_trip(sol_in, pool.quote_reserve, pool.base_reserve,
                                              fee_rate if fee_rate is not None else DEFAULT_FEE_RATE)
        except ValueError:
            sim_back = None

    candidates = [(v, m) for v, m in ((quote_back, "quotes"), (sim_back, "pool simulation")) if v is not None]
    route = list(dict.fromkeys(buy.quote.route_labels + (sell.quote.route_labels if sell.quote else [])))

    if sell.no_route or (sell.quote is None and not sell.error):
        estimate = ExitEstimate(sol_in, tokens_out, None, None, "none", None, sim_back,
                                buy.quote.price_impact_pct, None, route, FEES_NOTE)
        return estimate, _finding(Status.DANGER, Severity.CRITICAL, Certainty.CONFIRMED,
                                  "You could buy this token, but no route was found to sell it back to SOL.", pool)

    if not candidates:
        estimate = ExitEstimate(sol_in, tokens_out, None, None, "none", None, None,
                                buy.quote.price_impact_pct, None, route, FEES_NOTE)
        return estimate, _finding(Status.UNKNOWN, Severity.NONE, Certainty.UNAVAILABLE,
                                  f"Could not get a sell quote: {sell.error}", pool)

    sol_back, method = min(candidates, key=lambda c: c[0])
    if len(candidates) == 2:
        method = f"{method} (the more cautious of quotes and pool simulation)"
    cost = (1 - sol_back / sol_in) * 100
    estimate = ExitEstimate(
        sol_in=sol_in, tokens_out=tokens_out, sol_back=sol_back, round_trip_cost_pct=cost,
        method=method, quote_sol_back=quote_back, simulated_sol_back=sim_back,
        buy_price_impact_pct=buy.quote.price_impact_pct,
        sell_price_impact_pct=sell.quote.price_impact_pct if sell.quote else None,
        route=route, fees_note=FEES_NOTE,
    )

    text = (f"{sol_in:g} SOL in → about {sol_back:.4g} SOL back at snapshot prices, "
            f"a {cost:.1f}% round-trip cost.")
    if cost >= EXIT_CRITICAL_PCT:
        return estimate, _finding(Status.DANGER, Severity.CRITICAL, Certainty.CONFIRMED,
                                  text + " You would lose most of your money just entering and exiting.", pool)
    if cost >= EXIT_HIGH_PCT:
        return estimate, _finding(Status.DANGER, Severity.HIGH, Certainty.CONFIRMED,
                                  text + " The pool is too thin for this size.", pool)
    if cost >= EXIT_MEDIUM_PCT:
        return estimate, _finding(Status.WARNING, Severity.MEDIUM, Certainty.CONFIRMED,
                                  text + " Expect a noticeable loss from price impact.", pool)
    return estimate, _finding(Status.OK, Severity.NONE, Certainty.CONFIRMED, text, pool)
