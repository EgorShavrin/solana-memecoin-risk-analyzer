"""Deterministic fake Solana addresses for tests (valid base58, 32 bytes)."""
import hashlib

_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def b58encode(raw: bytes) -> str:
    num = int.from_bytes(raw, "big")
    out = ""
    while num:
        num, rem = divmod(num, 58)
        out = _ALPHABET[rem] + out
    return "1" * (len(raw) - len(raw.lstrip(b"\0"))) + out


def addr(name: str) -> str:
    return b58encode(hashlib.sha256(name.encode()).digest())


MINT = addr("mint")
POOL_RAY = addr("pool-raydium")
POOL_PUMPSWAP = addr("pool-pumpswap")
LP_MINT = addr("lp-mint")
DEV = addr("dev-wallet")
WHALE = addr("whale")
