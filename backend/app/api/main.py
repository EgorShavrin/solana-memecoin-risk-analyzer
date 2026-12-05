"""FastAPI transport layer: parse the request, run the scan, return the report."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.config import load_settings
from app.service import scan
from app.sources.live import LiveSources

from .mapping import to_response
from .schemas import ApiError, ScanReport, ScanRequest

settings = load_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    sources = LiveSources(settings)
    app.state.sources = sources  # tests may replace this with fake sources
    yield
    await sources.aclose()


app = FastAPI(
    title="Solana Memecoin Risk Analyzer API",
    version="1.0.0",
    description="Evidence-backed rug-pull checks and exit cost for a Solana token at your trade size.",
    lifespan=lifespan,
)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins,
                   allow_methods=["GET", "POST"], allow_headers=["Content-Type"])


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/scan", response_model=ScanReport, responses={400: {"model": ApiError}})
async def scan_token(req: ScanRequest) -> ScanReport:
    try:
        report = await scan(app.state.sources, req.mint, req.sol_amount, req.pool_link, req.social_link)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return to_response(report)
