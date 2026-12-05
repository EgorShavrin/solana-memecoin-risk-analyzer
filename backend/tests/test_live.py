"""Live adapters against a fake HTTP server (httpx.MockTransport)."""
import asyncio
import json

import pytest

httpx = pytest.importorskip("httpx")

from app.config import load_settings  # noqa: E402
from app.domain.constants import SOL_MINT  # noqa: E402
from app.sources.live import LiveSources  # noqa: E402

from . import samples  # noqa: E402
from .addrs import LP_MINT, MINT, POOL_RAY, WHALE, addr  # noqa: E402


def make(handler):
    settings = load_settings()
    return LiveSources(settings, httpx.AsyncClient(transport=httpx.MockTransport(handler)))


def rpc_handler(responses):
    def handler(request):
        method = json.loads(request.content)["method"]
        result = responses[method]
        if isinstance(result, Exception):
            raise result
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": result})
    return handler


def run(coro):
    return asyncio.run(coro)


def test_get_mint_ok():
    src = make(rpc_handler({"getAccountInfo": {"context": {"slot": 1}, "value": samples.rpc_mint()}}))
    r = run(src.get_mint(MINT))
    assert r.status.ok and r.data.decimals == 6 and r.status.fetched_at


def test_get_mint_rpc_error_becomes_failed_fetch():
    def handler(request):
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "error": {"code": -32602, "message": "Invalid param"}})
    r = run(make(handler).get_mint(MINT))
    assert not r.status.ok and "Invalid param" in r.status.detail


def test_timeout_is_reported():
    src = make(rpc_handler({"getAccountInfo": httpx.ReadTimeout("slow")}))
    r = run(src.get_mint(MINT))
    assert r.status.detail == "request timed out"


def test_largest_holders_with_owners():
    ta = addr("ta-0")
    src = make(rpc_handler({
        "getTokenLargestAccounts": {"context": {}, "value": samples.largest_accounts([(ta, 1000)])},
        "getMultipleAccounts": {"context": {}, "value": [samples.token_account(WHALE)]},
    }))
    r = run(src.get_largest_holders(MINT))
    assert r.data[0].owner == WHALE and r.data[0].amount_raw == 1000


def test_pools_and_quotes():
    def handler(request):
        url = str(request.url)
        if "dexscreener" in url:
            return httpx.Response(200, json=samples.dex_pairs())
        if "/quote" in url:
            q = dict(request.url.params)
            if q["inputMint"] == SOL_MINT:
                return httpx.Response(200, json=samples.jupiter_quote(SOL_MINT, MINT, q["amount"], 123))
            return httpx.Response(400, json=samples.JUPITER_NO_ROUTE)
        return httpx.Response(404)
    src = make(handler)
    pools = run(src.get_pools(MINT))
    assert pools.data.pools[0].address == POOL_RAY and pools.data.symbol == "SAMPLE"
    buy = run(src.get_quote(SOL_MINT, MINT, 500_000_000))
    assert buy.data.out_amount_raw == 123 and buy.status.name == "Buy quote (Jupiter)"
    sell = run(src.get_quote(MINT, SOL_MINT, 123))
    assert sell.data is None and sell.no_route


def test_quote_rate_limit_is_not_no_route():
    src = make(lambda request: httpx.Response(429, json={"error": "Too many requests"}))
    r = run(src.get_quote(SOL_MINT, MINT, 1))
    assert not r.no_route and r.status.detail == "HTTP 429"


def test_raydium_and_lp_info():
    def handler(request):
        if "raydium" in str(request.url):
            return httpx.Response(200, json=samples.raydium_pool())
        return rpc_handler({"getTokenSupply": {"context": {}, "value": {"amount": "0", "decimals": 9}}})(request)
    src = make(handler)
    ray = run(src.get_raydium_pool(POOL_RAY))
    assert ray.data.pool_type == "Standard" and ray.data.lp_mint == LP_MINT
    lp = run(src.get_lp_info(LP_MINT))
    assert lp.data.supply_raw == 0 and lp.data.holders == []
