"""Solana address validation and parsing addresses out of links."""

from __future__ import annotations

import re
from urllib.parse import urlparse

_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
_INDEX = {c: i for i, c in enumerate(_ALPHABET)}
_CANDIDATE = re.compile(r"[1-9A-HJ-NP-Za-km-z]{32,44}")


def b58decode(text: str) -> bytes:
    num = 0
    for ch in text:
        if ch not in _INDEX:
            raise ValueError(f"invalid base58 character: {ch!r}")
        num = num * 58 + _INDEX[ch]
    body = num.to_bytes((num.bit_length() + 7) // 8, "big") if num else b""
    leading_zeros = len(text) - len(text.lstrip("1"))
    return b"\x00" * leading_zeros + body


def is_valid_address(text: str) -> bool:
    """A Solana address is base58 text that decodes to exactly 32 bytes."""
    if not 32 <= len(text) <= 44:
        return False
    try:
        return len(b58decode(text)) == 32
    except ValueError:
        return False


def addresses_in_link(link: str) -> list[str]:
    """Every valid Solana address in a URL's path and query, in order.
    Works for Axiom, DexScreener, Solscan and similar links."""
    parsed = urlparse(link.strip())
    haystack = f"{parsed.path} {parsed.query}"
    found: list[str] = []
    for candidate in _CANDIDATE.findall(haystack):
        if is_valid_address(candidate) and candidate not in found:
            found.append(candidate)
    return found
