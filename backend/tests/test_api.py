import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from app.api.main import app  # noqa: E402

from .addrs import DEV, MINT  # noqa: E402
from .test_scan import FakeSources  # noqa: E402


@pytest.fixture
def client():
    with TestClient(app) as c:
        app.state.sources = FakeSources(lp_supply=1000, lp_holders=[(DEV, 900)])
        yield c


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_scan_returns_report(client):
    res = client.post("/api/scan", json={"mint": MINT, "sol_amount": 0.5})
    assert res.status_code == 200
    body = res.json()
    assert body["overall"] == "HIGH"
    assert body["exit"]["sol_in"] == 0.5
    assert all("fetched_at" in s for s in body["sources"])


def test_invalid_address_is_400(client):
    res = client.post("/api/scan", json={"mint": "1" * 40, "sol_amount": 0.5})
    assert res.status_code == 400


@pytest.mark.parametrize("payload", [{"mint": MINT, "sol_amount": 0}, {"mint": "short", "sol_amount": 1},
                                     {"mint": MINT, "sol_amount": 1, "extra": 1}])
def test_schema_validation_is_422(client, payload):
    assert client.post("/api/scan", json=payload).status_code == 422
