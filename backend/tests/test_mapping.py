import asyncio

import pytest

pytest.importorskip("pydantic")

from app.api.mapping import to_response  # noqa: E402
from app.service import scan  # noqa: E402

from .addrs import DEV, MINT  # noqa: E402
from .test_scan import FakeSources  # noqa: E402


def test_report_maps_to_api_schema():
    report = asyncio.run(scan(FakeSources(lp_supply=1000, lp_holders=[(DEV, 900)]), MINT, 0.5))
    data = to_response(report).model_dump(mode="json")
    assert data["overall"] == "HIGH"
    assert data["findings"][0]["status"] == "danger"
    assert data["findings"][0]["evidence"][0]["kind"] in {"token", "account", "pool", "tx"}
    assert "base_mint" not in data["pool"]
    assert data["exit"]["fees_note"]
