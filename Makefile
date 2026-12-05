.PHONY: install api web test types

install:
	cd backend && pip install -r requirements-dev.txt
	cd frontend && npm install

api:
	cd backend && uvicorn app.api.main:app --reload --port 8000 --env-file .env

web:
	cd frontend && npm run dev

test:
	cd backend && pytest -q

types:
	cd backend && python scripts/gen_ts_contract.py
