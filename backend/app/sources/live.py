"""Live data sources over HTTP: Solana JSON-RPC, DexScreener, Jupiter, Raydium.

Each method makes the request, hands the JSON to a pure parser in
`parse.py`, and returns a `Fetched` with a timestamp. Errors never raise out
of here: they become a failed `Fetched`, so the report can show exactly which
data was missing instead of failing the whole scan.
"""

from __future__ import annotations

from typing import Any

import httpx

from app.config import Settings
from app.domain.constants import SOL_MINT
from app.domain.models import LpInfo, MintInfo, Quote, TokenAccount

from . import parse
from .base import Fetched, PoolsData, RaydiumPoolData


class RpcError(Exception):
    pass


class LiveSources:
    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None):
        self.s = settings
        self.client = client or httpx.AsyncClient(timeout=settings.timeout_seconds,
                                                  headers={"User-Agent": "solana-risk-analyzer/1.0"})

    async def aclose(self) -> None:
        await self.client.aclose()

    # ---------- helpers ----------

    async def _rpc(self, method: str, params: list[Any]) -> Any:
        res = await self.client.post(self.s.rpc_url, json={"jsonrpc": "2.0", "id": 1,
                                                          "method": method, "params": params})
        res.raise_for_status()
        body = res.json()
        if "error" in body:
            raise RpcError(body["error"].get("message", str(body["error"])))
        return body["result"]

    async def _owners(self, token_accounts: list[str]) -> dict[str, str]:
        if not token_accounts:
            return {}
        result = await self._rpc("getMultipleAccounts", [token_accounts, {"encoding": "jsonParsed"}])
        return parse.parse_token_account_owners(token_accounts, result["value"])

    async def _largest_with_owners(self, mint: str) -> list[TokenAccount]:
        result = await self._rpc("getTokenLargestAccounts", [mint, {"commitment": "confirmed"}])
        largest = parse.parse_largest_accounts(result["value"])
        owners = await self._owners([a for a, _ in largest])
        return parse.build_token_accounts(largest, owners)

    @staticmethod
    def _why(exc: Exception) -> str:
        if isinstance(exc, httpx.TimeoutException):
            return "request timed out"
        if isinstance(exc, httpx.HTTPStatusError):
            return f"HTTP {exc.response.status_code}"
        if isinstance(exc, httpx.HTTPError):
            return f"network error ({type(exc).__name__})"
        return str(exc) or type(exc).__name__

    # ---------- ScanSources ----------

    async def get_mint(self, mint: str) -> Fetched[MintInfo]:
        name = "Mint account (RPC)"
        try:
            result = await self._rpc("getAccountInfo", [mint, {"encoding": "jsonParsed", "commitment": "confirmed"}])
            return Fetched.ok(name, parse.parse_mint_account(mint, result["value"]))
        except Exception as exc:  # noqa: BLE001 - every failure becomes report data
            return Fetched.fail(name, self._why(exc))

    async def get_largest_holders(self, mint: str) -> Fetched[list[TokenAccount]]:
        name = "Largest holders (RPC)"
        try:
            return Fetched.ok(name, await self._largest_with_owners(mint))
        except Exception as exc:  # noqa: BLE001
            return Fetched.fail(name, self._why(exc))

    async def get_pools(self, mint: str) -> Fetched[PoolsData]:
        name = "Pools (DexScreener)"
        try:
            res = await self.client.get(f"{self.s.dexscreener_base_url}/token-pairs/v1/solana/{mint}")
            res.raise_for_status()
            pairs = res.json()
            symbol, token_name = parse.token_identity(mint, pairs)
            pools = parse.parse_dexscreener_pairs(mint, pairs)
            return Fetched.ok(name, PoolsData(pools, symbol, token_name), f"{len(pools)} pool(s)")
        except Exception as exc:  # noqa: BLE001
            return Fetched.fail(name, self._why(exc))

    async def get_quote(self, input_mint: str, output_mint: str, amount_raw: int) -> Fetched[Quote]:
        name = "Buy quote (Jupiter)" if input_mint == SOL_MINT else "Sell quote (Jupiter)"
        headers = {"x-api-key": self.s.jupiter_api_key} if self.s.jupiter_api_key else {}
        params = {"inputMint": input_mint, "outputMint": output_mint, "amount": str(amount_raw),
                  "slippageBps": str(self.s.slippage_bps), "restrictIntermediateTokens": "true"}
        try:
            res = await self.client.get(f"{self.s.jupiter_base_url}/quote", params=params, headers=headers)
        except Exception as exc:  # noqa: BLE001
            return Fetched.fail(name, self._why(exc))
        try:
            body = res.json()
        except ValueError:
            return Fetched.fail(name, f"HTTP {res.status_code}, unreadable response")
        if res.status_code >= 500 or res.status_code in (401, 403, 429):
            return Fetched.fail(name, f"HTTP {res.status_code}")
        try:
            return Fetched.ok(name, parse.parse_jupiter_quote(body))
        except ValueError as exc:
            # A 4xx/200 answer without a route means the provider looked and found none.
            return Fetched.fail(name, str(exc), no_route=True)

    async def get_raydium_pool(self, pool_id: str) -> Fetched[RaydiumPoolData]:
        name = "Raydium pool (Raydium API)"
        try:
            res = await self.client.get(f"{self.s.raydium_base_url}/pools/info/ids", params={"ids": pool_id})
            res.raise_for_status()
            pool_type, lp_mint, fee = parse.parse_raydium_pool(res.json())
            return Fetched.ok(name, RaydiumPoolData(pool_type, lp_mint, fee), pool_type)
        except Exception as exc:  # noqa: BLE001
            return Fetched.fail(name, self._why(exc))

    async def get_lp_info(self, lp_mint: str) -> Fetched[LpInfo]:
        name = "LP token (RPC)"
        try:
            supply = await self._rpc("getTokenSupply", [lp_mint])
            supply_raw = int(supply["value"]["amount"])
            holders = await self._largest_with_owners(lp_mint) if supply_raw > 0 else []
            return Fetched.ok(name, parse.build_lp_info(lp_mint, supply_raw, holders))
        except Exception as exc:  # noqa: BLE001
            return Fetched.fail(name, self._why(exc))
