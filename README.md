# Twiggy Genie

Order food from any AI assistant, over MCP.

**Live:** https://twiggy-genie-mf1d.onrender.com (API docs at `/docs`, MCP server at `/mcp`)

**Status:** the Commerce API, safety rules and MCP server are done. Genie chat and evals come next.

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

## Connect an AI assistant (MCP)

The server speaks Streamable HTTP at `/mcp`. Every request needs a user's token, from the step above or from `POST /api/auth/login`.

**Cursor:** add this to `~/.cursor/mcp.json`:

```json
{
  "mcpServers": {
    "twiggy": {
      "url": "https://twiggy-genie-mf1d.onrender.com/mcp",
      "headers": { "Authorization": "Bearer PASTE_TOKEN_HERE" }
    }
  }
}
```

**MCP Inspector:** run `npx @modelcontextprotocol/inspector`, choose Streamable HTTP, enter the same URL and add the same `Authorization` header.

| Tool | What it does |
|---|---|
| `search_restaurants` | Finds open restaurants with dishes that are safe for the user |
| `get_menu` | Shows a full menu and marks blocked dishes |
| `add_to_cart` | Adds a dish, changes its quantity or removes it |
| `view_cart` | Shows items, total and delivery time |
| `preview_order` | Checks the cart and returns a `confirmation_id`, valid for 10 minutes |
| `place_order` | Needs that `confirmation_id`. Asks again above ₹2,000 or above the user's budget |
| `track_order` | Shows the order's status |
| `cancel_order` | Cancels an order that is not being prepared yet |

To check a server from end to end with a real MCP client:

```powershell
cd backend
python scripts/check_mcp.py https://twiggy-genie-mf1d.onrender.com
```

## Run tests

```powershell
cd backend
pytest
```

Tests use a temporary SQLite file, so they never touch your real database. Set `TEST_DATABASE_URL` to an empty Postgres database to also test row locking.
