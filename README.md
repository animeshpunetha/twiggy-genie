# Twiggy Genie

Order food from any AI assistant, over MCP.

**Live:** https://twiggy-genie-mf1d.onrender.com ("Try it without an account" opens a demo user; API docs at `/docs`, MCP server at `/mcp`)

**Status:** the Commerce API, safety rules, MCP server, Genie agent and website are done. Evals come next.

## Run locally (Windows PowerShell)

1. Copy `.env.example` to `.env` in the repo root and fill in `DATABASE_URL`, `JWT_SECRET` and `GEMINI_API_KEY`.
2. Then:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs. The first start creates the tables and loads the dataset.

3. For the website, install Node.js 22.12 or newer. Then, in a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. On the live site, `npm run build` creates `frontend/dist` and FastAPI serves it, so there is only one server.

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

## Chat with Genie in the terminal

Start the server, then in a second terminal:

```powershell
cd backend
.venv\Scripts\Activate.ps1
python scripts/chat.py --diet veg --allergens peanut --city Bengaluru
```

Genie is a small loop around Gemini that uses the same `/mcp` tools as every other assistant. It places an order only if the user has already seen the preview and their latest message says yes. That check is in `app/agent/gate.py`, not in the prompt.

## Run the evals

`evals/run_evals.py` sends all 40 sample requests to a running server, answers yes when Genie asks, and checks the saved orders against the dataset. From the repo root, with the backend's virtual environment active:

```powershell
python evals/run_evals.py https://twiggy-genie-mf1d.onrender.com --name first-run
```

It saves every chat and a summary in `evals/results`. If it stops at Gemini's usage limit, run the same command again to continue.

## Run tests

```powershell
cd backend
pytest
```

Tests use a temporary SQLite file, so they never touch your real database. Set `TEST_DATABASE_URL` to an empty Postgres database to also test row locking.
