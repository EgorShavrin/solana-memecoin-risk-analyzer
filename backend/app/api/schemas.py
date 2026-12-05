"""HTTP request/response schemas: the single source of truth for the client.
`scripts/gen_ts_contract.py` generates frontend/src/api/contract.gen.ts from these."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ScanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mint: str = Field(min_length=32, max_length=44, description="Token mint address")
    sol_amount: float = Field(gt=0, le=1000, description="Planned buy size in SOL")
    pool_link: str | None = Field(None, max_length=500, description="Optional Axiom/DexScreener pool link")
    social_link: str | None = Field(None, max_length=500, description="Optional post where you found the coin")


class EvidenceOut(BaseModel):
    label: str
    kind: Literal["token", "account", "pool", "tx"]
    address: str


class FindingOut(BaseModel):
    id: str
    category: Literal["token", "holders", "liquidity", "exit"]
    title: str
    status: Literal["danger", "warning", "ok", "unknown"]
    severity: Literal["critical", "high", "medium", "low", "none"]
    certainty: Literal["confirmed", "inferred", "unavailable"]
    explanation: str
    evidence: list[EvidenceOut]
    source: str
    critical_check: bool


class HolderOut(BaseModel):
    owner: str
    token_account: str
    pct_of_supply: float
    label: str


class ExitOut(BaseModel):
    sol_in: float
    tokens_out: float | None
    sol_back: float | None
    round_trip_cost_pct: float | None
    method: str
    quote_sol_back: float | None
    simulated_sol_back: float | None
    buy_price_impact_pct: float | None
    sell_price_impact_pct: float | None
    route: list[str]
    fees_note: str


class PoolOut(BaseModel):
    address: str
    dex: str
    labels: list[str]
    quote_symbol: str
    liquidity_usd: float | None
    base_reserve: float | None
    quote_reserve: float | None
    url: str


class SourceOut(BaseModel):
    name: str
    fetched_at: str
    ok: bool
    detail: str


class ScanReport(BaseModel):
    mint: str
    token_symbol: str | None
    token_name: str | None
    overall: Literal["HIGH", "ELEVATED", "LOW", "INCOMPLETE"]
    main_reason: str
    findings: list[FindingOut]
    holders: list[HolderOut]
    exit: ExitOut | None
    pool: PoolOut | None
    pool_note: str
    sources: list[SourceOut]
    not_checked: list[str]
    social_link: str | None
    generated_at: str


class ApiError(BaseModel):
    detail: str
