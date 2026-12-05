"""Fails if frontend/src/api/contract.gen.ts no longer matches the API schemas."""
import pytest

pytest.importorskip("pydantic")

from scripts.gen_ts_contract import OUTPUT, build  # noqa: E402


def test_generated_typescript_is_up_to_date():
    assert OUTPUT.read_text() == build(), "Run: python scripts/gen_ts_contract.py"
