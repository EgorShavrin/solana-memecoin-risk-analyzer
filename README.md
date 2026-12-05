# Solana Memecoin Risk Analyzer

Paste a Solana token's mint address and how much SOL you plan to spend. The app
fetches the current on-chain and market state and returns a report with:

- **Rug-pull warning signs**: mint authority, freeze authority, and risky Token-2022 extensions
- **Who controls the supply**: holder concentration, with pool and burn accounts removed
- **Who controls the liquidity**: whether someone holds the LP tokens and can pull the pool
- **What it costs to exit at your size**: buy quote → sell quote back to SOL, checked against a pool simulation
- **Evidence for every finding**: a Solscan link to the account or token behind it
- **A clear split** between *confirmed* facts, *inferred* conclusions and *unavailable* data

**Stack:** React · TypeScript · Vite · Python · FastAPI · Pydantic · httpx · pytest · GitHub Actions

![Screenshot](docs/screenshot.png)
*(Screenshot made with sample data.)*

---

## How it works

```
frontend/ (React + TS)  ──POST /api/scan──▶  backend/app/api/        FastAPI routes + Pydantic schemas
                                              backend/app/service.py   runs one scan (parallel fetches)
                                              backend/app/sources/     data source adapters (HTTP)
                                                 live.py   Solana RPC, DexScreener, Jupiter, Raydium
                                                 parse.py  pure JSON -> domain parsers
                                              backend/app/domain/      all the checks (pure Python)
                                                 token_checks.py  holders.py  liquidity.py
                                                 exit.py  rules.py
```

- **The checks don't know about HTTP.** `app/domain` uses only the standard library.
  `service.py` depends on a `ScanSources` protocol, so tests pass in fake sources
  with recorded data, and the RPC provider can be swapped without touching any check.
- **Missing data is part of the report, not a crash.** Every source call returns
  its data plus a timestamp and error detail. If a key check can't be verified,
  the result is **Incomplete scan**, never "Low risk".
- **One shared type contract.** The Pydantic schemas generate
  `frontend/src/api/contract.gen.ts` (`backend/scripts/gen_ts_contract.py`).
  CI fails if the generated file is out of date.

### Data sources

| Source | Used for |
|---|---|
| Solana JSON-RPC (any provider) | Mint account (authorities, Token-2022 extensions), largest token accounts and their owners, LP token supply and holders |
| DexScreener | Pools for the token, liquidity, reserves |
| Jupiter quote API | Buy quote for your SOL amount, then sell quote for the exact tokens received |
| Raydium API v3 | Pool type and LP mint for Raydium pools |

### Checks

| Check | Result |
|---|---|
| Mint authority | Active → **critical**: supply can be inflated |
| Freeze authority | Active → **critical**: your tokens can be frozen |
| Token-2022 | Permanent delegate, frozen-by-default, non-transferable, paused → critical; transfer hook (inferred), transfer fee, pause authority → high/medium |
| Holder concentration | Top wallet ≥ 10% or top 10 ≥ 30% → high; top 10 ≥ 15% → medium (pool + burn accounts excluded, accounts grouped by owner) |
| Pool depth | < $10k → high, < $50k → medium |
| Withdrawal rights | Raydium AMM v4/CPMM: LP supply 0 → burned; one address ≥ 50% of LP → **critical**, ≥ 10% → high. pump.fun bonding curve → no LP (inferred). Other DEXes → unavailable |
| Exit at your size | No sell route → **critical**; round-trip cost ≥ 50% critical, ≥ 25% high, ≥ 10% medium |

**Exit estimate.** Two quotes against the same snapshot are not a real round
trip. For constant-product SOL pools, the app also simulates the buy and then
the sell on the pool reserves, and reports the more cautious of the two. The
report says which fees are included.

### Overall result (explicit rules, first match wins)

1. **HIGH**: any confirmed critical problem, or two or more high-severity problems
2. **INCOMPLETE**: a critical check (token settings, liquidity control, exit) couldn't be verified
3. **ELEVATED**: any high or medium problem
4. **LOW**: everything checked, nothing serious

There is no numeric score on purpose. A score should wait until there are
enough saved scans to test whether it actually predicts anything.

### Not in this version (listed in every report)

- Linked wallets (shared funding / transfers between top holders)
- Early or large holders selling right now
- Liquidity withdrawals over time
- Recent successful sells by ordinary wallets
- Withdrawal-rights checks for PumpSwap, Meteora, Orca and Raydium CLMM

---

## Run it locally

Needs Python 3.11+ and Node 18+.

```bash
# Back end  (http://localhost:8000, API docs at /docs)
cd backend
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                                  # then edit it (see below)
uvicorn app.api.main:app --reload --port 8000 --env-file .env

# Front end  (http://localhost:5173), in a second terminal
cd frontend
npm install
npm run dev
```

**Settings (`backend/.env`):**
- `SOLANA_RPC_URL`: the public endpoint works but is heavily rate-limited, and
  some providers block `getTokenLargestAccounts`. A free key from Helius,
  QuickNode or similar is much more reliable.
- `JUPITER_API_KEY`: optional. Without it, the free lite quote endpoint is used.

## Tests

```bash
cd backend
pytest -q
```

| File | What it covers |
|---|---|
| `test_parse.py` | Address validation, link parsing, every JSON parser (RPC, DexScreener, Jupiter, Raydium) |
| `test_checks.py` | Every check and threshold, pool simulation math, exit edge cases |
| `test_scan.py` | Full scans with fake sources: clean token, LP rug risk, no sell route, RPC down, unsupported DEX, pool link |
| `test_live.py` | HTTP adapters against a mock transport: timeouts, RPC errors, 429 vs no-route |
| `test_api.py` | FastAPI endpoints and validation |
| `test_mapping.py`, `test_codegen.py`, `test_contract_sync.py` | API mapping and the generated TypeScript contract |

---

*This tool reads a snapshot of public data. It can be wrong, incomplete or out
of date, and a "low risk" result does not mean a token is safe. Not financial advice.*
