"""Sample responses shaped like the real APIs (Solana JSON-RPC jsonParsed,
DexScreener, Jupiter, Raydium API v3). Addresses are fake but valid."""

from app.domain.constants import SOL_MINT, SPL_TOKEN_PROGRAM, TOKEN_2022_PROGRAM

from .addrs import DEV, LP_MINT, MINT, POOL_PUMPSWAP, POOL_RAY, addr


def rpc_mint(*, program=SPL_TOKEN_PROGRAM, mint_authority=None, freeze_authority=None,
             supply="1000000000000000", decimals=6, extensions=None):
    info = {"decimals": decimals, "freezeAuthority": freeze_authority, "isInitialized": True,
            "mintAuthority": mint_authority, "supply": supply}
    if extensions is not None:
        info["extensions"] = extensions
    return {"data": {"parsed": {"info": info, "type": "mint"}, "program": "spl-token", "space": 82},
            "executable": False, "lamports": 1461600, "owner": program, "rentEpoch": 0, "space": 82}


RISKY_T22_EXTENSIONS = [
    {"extension": "transferFeeConfig", "state": {
        "transferFeeConfigAuthority": DEV, "withdrawWithheldAuthority": DEV, "withheldAmount": 0,
        "olderTransferFee": {"epoch": 600, "maximumFee": 1000000, "transferFeeBasisPoints": 100},
        "newerTransferFee": {"epoch": 601, "maximumFee": 1000000, "transferFeeBasisPoints": 1000}}},
    {"extension": "permanentDelegate", "state": {"delegate": DEV}},
    {"extension": "transferHook", "state": {"authority": DEV, "programId": addr("hook-program")}},
    {"extension": "metadataPointer", "state": {"authority": DEV, "metadataAddress": MINT}},
]


def largest_accounts(rows):
    """rows: [(token_account, raw_amount)] -> getTokenLargestAccounts value."""
    return [{"address": a, "amount": str(amt), "decimals": 6, "uiAmount": amt / 1e6,
             "uiAmountString": str(amt / 1e6)} for a, amt in rows]


def token_account(owner, mint=MINT, amount="0"):
    return {"data": {"parsed": {"info": {"isNative": False, "mint": mint, "owner": owner, "state": "initialized",
                                         "tokenAmount": {"amount": amount, "decimals": 6}},
                                "type": "account"}, "program": "spl-token", "space": 165},
            "owner": SPL_TOKEN_PROGRAM}


def dex_pairs():
    return [
        {"chainId": "solana", "dexId": "raydium", "url": "https://dexscreener.com/solana/x",
         "pairAddress": POOL_RAY, "labels": ["CPMM"],
         "baseToken": {"address": MINT, "name": "Sample Coin", "symbol": "SAMPLE"},
         "quoteToken": {"address": SOL_MINT, "name": "Wrapped SOL", "symbol": "SOL"},
         "priceNative": "0.000001", "priceUsd": "0.0002",
         "liquidity": {"usd": 84000, "base": 200000000, "quote": 210.5},
         "pairCreatedAt": 1764800000000},
        {"chainId": "solana", "dexId": "pumpswap", "url": "https://dexscreener.com/solana/y",
         "pairAddress": POOL_PUMPSWAP, "labels": [],
         "baseToken": {"address": MINT, "name": "Sample Coin", "symbol": "SAMPLE"},
         "quoteToken": {"address": SOL_MINT, "name": "Wrapped SOL", "symbol": "SOL"},
         "liquidity": {"usd": 9000, "base": 20000000, "quote": 22.0}},
        {"chainId": "base", "dexId": "uniswap", "pairAddress": "0xabc",
         "baseToken": {"address": MINT}, "quoteToken": {"address": "0xdef"}},
    ]


def jupiter_quote(in_mint, out_mint, in_amount, out_amount, impact="0.0123", label="Raydium CPMM"):
    return {"inputMint": in_mint, "inAmount": str(in_amount), "outputMint": out_mint,
            "outAmount": str(out_amount), "otherAmountThreshold": str(int(out_amount * 0.99)),
            "swapMode": "ExactIn", "slippageBps": 50, "platformFee": None, "priceImpactPct": impact,
            "routePlan": [{"swapInfo": {"ammKey": POOL_RAY, "label": label, "inputMint": in_mint,
                                        "outputMint": out_mint, "inAmount": str(in_amount),
                                        "outAmount": str(out_amount)}, "percent": 100}],
            "contextSlot": 380000000, "timeTaken": 0.01}


JUPITER_NO_ROUTE = {"error": "Could not find any route", "errorCode": "COULD_NOT_FIND_ANY_ROUTE"}


def raydium_pool(pool_type="Standard", lp_as_object=True):
    lp = {"address": LP_MINT, "decimals": 9, "symbol": ""} if lp_as_object else LP_MINT
    return {"id": "req-1", "success": True, "data": [
        {"type": pool_type, "programId": addr("cpmm-program"), "id": POOL_RAY, "lpMint": lp,
         "feeRate": 0.0025, "tvl": 84000}]}


TOKEN_2022 = TOKEN_2022_PROGRAM
