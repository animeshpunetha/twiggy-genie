# Twiggy Genie

Order food from any AI assistant, over MCP.

**Live:** https://twiggy-genie-mf1d.onrender.com (API docs at `/docs`)

**Status:** Phase 1 done: accounts, search, menus, carts, orders and safety rules. The MCP server, Genie chat and evals come next.

## Run locally (Windows PowerShell)

1. Copy `.env.example` to `.env` in the repo root and fill in `DATABASE_URL` and `JWT_SECRET`.
2. Then:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs. The first start creates the tables and loads the dataset.

## Get a test token

```
POST /api/eval/token
{"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}
```

This creates a fresh user and returns `{"token": "..."}`. Send it as `Authorization: Bearer <token>`.

## Run tests

```powershell
cd backend
pytest
```

Tests use a temporary SQLite file, so they never touch your real database. Set `TEST_DATABASE_URL` to an empty Postgres database to also test row locking.
