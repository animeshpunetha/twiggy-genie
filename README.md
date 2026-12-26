# Twiggy Genie

Order food from any AI assistant, over MCP.

**Live:** https://twiggy-genie-mf1d.onrender.com ("Try it without an account" opens a demo user; API docs at `/docs`, MCP server at `/mcp`)

**Try it:** click "Try it without an account", then ask for "something spicy under ₹300". How it works is in [ARCHITECTURE.md](ARCHITECTURE.md).

## Features

| Brief | Feature | Status |
|---|---|---|
| M1 | Sign up, log in, profile with diet, allergens and budget | Done |
| M2 | Search, menus, carts and orders with a live status simulator | Done |
| M3 | MCP server with 8 typed tools and a token per user | Done, tested in MCP Inspector and Cursor |
| M4 | Genie: multi-turn orders, one clarifying question, a preview and a yes | Done |
| M5 | Diet, allergen, ₹2,000 and prompt injection guardrails in code | Done |
| M6 | Evals over all 40 sample requests | Done, [results below](#results) |
| G1 | Streaming replies with a readable list of steps | Done |
| G2 | "My usual" from past orders | Done |
| G3 | Live order status in the chat | Done |
| Bonus | Voice: press Speak, and Genie answers aloud (Chrome, Edge or Safari) | Done |
| Bonus | Hinglish: "kuch halka sa khana hai" | Done |
| Bonus | Suggestions that suit the time of day | Done |
| Bonus | Group orders | Not built |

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

## Test login

A demo account on the live site, with no personal data in it:

- **Email:** `demo@example.com`
- **Password:** `twiggy-demo-2026`

Its profile is vegetarian with a peanut allergy, in Bengaluru, with a usual budget of ₹500. For automated tests, use a token instead:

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

### Results

All 40 requests, run once against the live site with `gemini-3.5-flash-lite`, before any fixes ([full chats](evals/results/first-run.json)):

| Measure | First run |
|---|---|
| Task success | 39 of 40 (98%) |
| Constraint violations | 1 |
| Replies in the wrong language | 29 of 92 |
| Average tool calls per request | 4.7 |
| Time per message | 6.2 s median, 17.1 s at the 95th percentile |
| Cost per request at paid prices | $0.0093 |

**The failure:** request 34, "a dessert under 150" in Hyderabad. No dessert there fits, so Genie offered something else, forgot the limit and ordered Lemon Rice for ₹409.

| Attempt | Request 34 |
|---|---|
| Stronger instructions in the prompt | Still failed: ordered a ₹184 dish ([chat](evals/results/after-fix.json)) |
| Limit enforced in code, in `app/agent/gate.py` | Passed: Genie tried a ₹184 dish, and the preview was refused each time ([chat](evals/results/after-code-fix.json)) |

Only request 34 was run again after the fixes, to save model calls, so the table above is still the only full run.

**What the score doesn't show:**

- The five "make it two" requests start with an empty cart, so they only check that Genie asks what to order.
- In 11 requests, nothing in the dataset fits. Those pass if Genie says so first and breaks no rule.
- The language measure was added after the first run and calculated from its saved chats.

## Run tests

```powershell
cd backend
pytest
```

Tests use a temporary SQLite file, so they never touch your real database. Set `TEST_DATABASE_URL` to an empty Postgres database to also test row locking.

## How AI was used

- **Claude** wrote most of the code, tests and docs, one phase at a time, from a plan agreed before any code was written.
- **Decisions made by me:** Python and FastAPI, free hosting while building and a small always-on Render plan for the submission, a simple agent loop without LangGraph, no delivery fee, and a second yes when an order goes over the user's own budget.
- **Checks:** I ran the tests on my laptop and pushed every commit. The live site was tested after each phase, and the first eval run was saved before anything was fixed.
- **Gemini** (`gemini-3.5-flash-lite`) runs Genie in the live app.
