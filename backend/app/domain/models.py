"""Plain data types for the analysis. Standard library only, so every check can
be tested without FastAPI, Pydantic or network access."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Status(str, Enum):
    DANGER = "danger"
    WARNING = "warning"
    OK = "ok"
    UNKNOWN = "unknown"  # data unavailable or not supported


class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


class Certainty(str, Enum):
    CONFIRMED = "confirmed"  # read directly from on-chain or API data
    INFERRED = "inferred"  # a reasonable conclusion, not proven
    UNAVAILABLE = "unavailable"  # we could not get the data


class Overall(str, Enum):
    HIGH = "HIGH"
    ELEVATED = "ELEVATED"
    LOW = "LOW"
    INCOMPLETE = "INCOMPLETE"


class EvidenceKind(str, Enum):
    TOKEN = "token"
    ACCOUNT = "account"
    POOL = "pool"
    TX = "tx"


@dataclass(frozen=True)
class Evidence:
    label: str
    kind: EvidenceKind
    address: str


@dataclass(frozen=True)
class Finding:
    id: str
    category: str  # "token" | "holders" | "liquidity" | "exit"
    title: str
    status: Status
    severity: Severity
    certainty: Certainty
    explanation: str
    evidence: list[Evidence] = field(default_factory=list)
    source: str = ""
    critical_check: bool = False  # if unknown, the scan is incomplete


@dataclass(frozen=True)
class SourceStatus:
    name: str
    fetched_at: str  # ISO 8601 UTC
    ok: bool
    detail: str = ""


# ---------- parsed inputs ----------

@dataclass(frozen=True)
class MintInfo:
    address: str
    program: str  # "spl-token" | "token-2022" | "unknown"
    decimals: int
    supply_raw: int
    mint_authority: str | None
    freeze_authority: str | None
    extensions: list[dict] = field(default_factory=list)

    @property
    def supply(self) -> float:
        return self.supply_raw / 10**self.decimals


@dataclass(frozen=True)
class TokenAccount:
    address: str
    owner: str | None  # wallet or program that controls the account
    amount_raw: int


@dataclass(frozen=True)
class Pool:
    address: str
    dex: str  # DexScreener dexId, e.g. "raydium", "pumpswap", "pumpfun"
    labels: list[str]
    base_mint: str
    quote_mint: str
    quote_symbol: str
    liquidity_usd: float | None
    base_reserve: float | None  # UI units
    quote_reserve: float | None  # UI units
    url: str = ""


@dataclass(frozen=True)
class Quote:
    in_amount_raw: int
    out_amount_raw: int
    price_impact_pct: float | None
    route_labels: list[str]


@dataclass(frozen=True)
class LpInfo:
    """LP-token data for pools that use LP tokens (e.g. Raydium AMM v4 / CPMM)."""
    lp_mint: str
    supply_raw: int
    holders: list[TokenAccount]


# ---------- outputs ----------

@dataclass(frozen=True)
class HolderRow:
    owner: str
    token_account: str
    pct_of_supply: float
    label: str  # "wallet" | "pool" | "burn" | "known program"


@dataclass(frozen=True)
class ExitEstimate:
    sol_in: float
    tokens_out: float | None
    sol_back: float | None
    round_trip_cost_pct: float | None
    method: str  # how sol_back was chosen
    quote_sol_back: float | None
    simulated_sol_back: float | None
    buy_price_impact_pct: float | None
    sell_price_impact_pct: float | None
    route: list[str]
    fees_note: str


@dataclass(frozen=True)
class Report:
    mint: str
    token_symbol: str | None
    token_name: str | None
    overall: Overall
    main_reason: str
    findings: list[Finding]
    holders: list[HolderRow]
    exit: ExitEstimate | None
    pool: Pool | None
    pool_note: str
    sources: list[SourceStatus]
    not_checked: list[str]
    social_link: str | None
    generated_at: str
