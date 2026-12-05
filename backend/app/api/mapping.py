"""Convert the domain Report dataclass into the API schema."""

from __future__ import annotations

from dataclasses import asdict
from enum import Enum
from typing import Any

from app.domain.models import Report

from .schemas import PoolOut, ScanReport

_POOL_FIELDS = set(PoolOut.model_fields)


def _plain(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_plain(v) for v in value]
    return value


def to_response(report: Report) -> ScanReport:
    data = _plain(asdict(report))
    if data["pool"] is not None:  # drop internal fields (mints) the client doesn't need
        data["pool"] = {k: v for k, v in data["pool"].items() if k in _POOL_FIELDS}
    return ScanReport.model_validate(data)
