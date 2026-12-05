"""Settings from environment variables (see .env.example)."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    rpc_url: str
    jupiter_base_url: str
    jupiter_api_key: str | None
    dexscreener_base_url: str
    raydium_base_url: str
    timeout_seconds: float
    slippage_bps: int
    cors_origins: list[str]


def load_settings() -> Settings:
    key = os.getenv("JUPITER_API_KEY") or None
    default_jup = "https://api.jup.ag/swap/v1" if key else "https://lite-api.jup.ag/swap/v1"
    return Settings(
        rpc_url=os.getenv("SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com"),
        jupiter_base_url=os.getenv("JUPITER_BASE_URL", default_jup).rstrip("/"),
        jupiter_api_key=key,
        dexscreener_base_url=os.getenv("DEXSCREENER_BASE_URL", "https://api.dexscreener.com").rstrip("/"),
        raydium_base_url=os.getenv("RAYDIUM_BASE_URL", "https://api-v3.raydium.io").rstrip("/"),
        timeout_seconds=float(os.getenv("HTTP_TIMEOUT_SECONDS", "10")),
        slippage_bps=int(os.getenv("QUOTE_SLIPPAGE_BPS", "100")),
        cors_origins=[o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()],
    )
