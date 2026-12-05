"""Generate frontend/src/api/contract.gen.ts from the Pydantic API schemas.

Usage (from the backend folder):
    python scripts/gen_ts_contract.py          # write the file
    python scripts/gen_ts_contract.py --check  # exit 1 if the file is out of date (CI)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from pydantic.json_schema import models_json_schema  # noqa: E402

from app.api.schemas import ApiError, ScanReport, ScanRequest  # noqa: E402
from app.contract_codegen import render_module  # noqa: E402

OUTPUT = BACKEND.parent / "frontend" / "src" / "api" / "contract.gen.ts"


def build() -> str:
    _, top = models_json_schema(
        [(ScanRequest, "validation"), (ScanReport, "serialization"), (ApiError, "serialization")],
        ref_template="#/$defs/{model}",
    )
    return render_module(top["$defs"])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="fail if the file is out of date")
    args = parser.parse_args()

    content = build()
    if args.check:
        current = OUTPUT.read_text() if OUTPUT.exists() else ""
        if current != content:
            print(f"{OUTPUT} is out of date. Run: python scripts/gen_ts_contract.py", file=sys.stderr)
            return 1
        print("TypeScript contract is up to date.")
        return 0

    OUTPUT.write_text(content)
    print(f"Wrote {OUTPUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
