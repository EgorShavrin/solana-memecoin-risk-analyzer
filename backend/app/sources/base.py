"""The interface the scan service needs from data sources.

The service depends only on this protocol, so tests can pass in fake sources
with recorded data, and the live HTTP adapters can be swapped out (for example
a different RPC provider) without touching the analysis.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Generic, Protocol, TypeVar

from app.domain.models import LpInfo, MintInfo, Pool, Quote, SourceStatus, TokenAccount

T = TypeVar("T")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(frozen=True)
class Fetched(Generic[T]):
    """One source call: the data (or None), when it was fetched, and what went wrong."""
    data: T | None
    status: SourceStatus
    no_route: bool = False  # quotes only: provider says there is no route

    @classmethod
    def ok(cls, name: str, data: T, detail: str = "") -> "Fetched[T]":
        return cls(data, SourceStatus(name, now_iso(), True, detail))

    @classmethod
    def fail(cls, name: str, detail: str, no_route: bool = False) -> "Fetched[T]":
        return cls(None, SourceStatus(name, now_iso(), False, detail), no_route)


@dataclass(frozen=True)
class PoolsData:
    pools: list[Pool]
    symbol: str | None
    name: str | None


@dataclass(frozen=True)
class RaydiumPoolData:
    pool_type: str
    lp_mint: str | None
    fee_rate: float | None


class ScanSources(Protocol):
    async def get_mint(self, mint: str) -> Fetched[MintInfo]: ...
    async def get_largest_holders(self, mint: str) -> Fetched[list[TokenAccount]]: ...
    async def get_pools(self, mint: str) -> Fetched[PoolsData]: ...
    async def get_quote(self, input_mint: str, output_mint: str, amount_raw: int) -> Fetched[Quote]: ...
    async def get_raydium_pool(self, pool_id: str) -> Fetched[RaydiumPoolData]: ...
    async def get_lp_info(self, lp_mint: str) -> Fetched[LpInfo]: ...
