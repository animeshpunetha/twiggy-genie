# Architecture

One FastAPI app serves the website, the Commerce API and the MCP server. Every route goes through the same services and safety rules, so **if the AI is fooled, the backend still says no**.

```mermaid
flowchart LR
  A["AI assistants (Cursor, MCP Inspector)"] -->|bearer token| M["/mcp: 8 tools"]
  W["Website (React)"] -->|chat, SSE| G["Genie agent loop"]
  W -->|login, profile, cart, tracking| R["/api routes"]
  G <--> L["Gemini"]
  G -->|same token| M
  M --> S["Services"]
  R --> S
  S --> D["Domain rules: diet, allergens, ETA, status"]
  S --> P[("Postgres")]
```

## Code layout

| Folder | Job |
|---|---|
| `backend/app/domain` | Pure rules with no database, web or AI code |
| `backend/app/services` | Catalogue, cart, checkout, orders and accounts. The only code that changes data |
| `backend/app/mcp` | The 8 tools, as thin wrappers over the services |
| `backend/app/api` | HTTP routes and server-sent events (SSE) |
| `backend/app/agent` | Genie's loop, prompt, Gemini client and `gate.py` |
| `frontend/src` | The React website |
| `evals` | The eval script and its saved results |

## Data model

```mermaid
erDiagram
  users ||--|| profiles : has
  users ||--|| carts : has
  carts ||--o{ cart_items : contains
  users ||--o{ confirmations : gets
  users ||--o{ orders : places
  orders ||--|{ order_items : contains
  users ||--o{ chat_messages : writes
  restaurants ||--o{ dishes : serves
  dishes ||--o{ cart_items : "added as"
```

- Each user has one cart, and a cart holds food from one restaurant.
- `order_items` copies the dish name and price, so later menu changes don't rewrite old orders.
- `chat_messages` stores Gemini's own message format, because its signatures must be sent back unchanged.

## How an order is placed

1. `preview_order` checks the cart and saves a confirmation id. The id belongs to one user and one exact cart (dishes, quantities, prices and address), and lasts 10 minutes.
2. `place_order` locks the cart row, then checks that the id is the user's own, unexpired and unused, and that the cart hasn't changed. It runs the safety rules again.
3. If the total is above ₹2,000 or above the user's budget, the first `place_order` orders nothing and returns a new id. Only that second id places the order.
4. The id is marked as used in the same transaction as the order. If two calls arrive together, the second waits for the lock and then finds the id already used.

Genie adds two checks of its own in `agent/gate.py`, using the user's words rather than the AI's:

- **The yes check:** `place_order` runs only if the preview was shown in an earlier message and the user's latest message says yes.
- **The spending limit:** "under 150" is remembered for the whole chat, and any preview above it is refused.

**Why in code?** The AI can ignore a prompt, and other assistants never see ours. The evals showed this: a stronger prompt didn't stop Genie going over a ₹150 limit, but the code check did.

## Safety

| Risk | Protection |
|---|---|
| Dish breaks the user's diet or allergies | Checked when adding, previewing and placing, because a profile can change in between |
| Prompt injection in restaurant descriptions | Descriptions are never returned by any tool, so the AI never reads them |
| An allergen the menu doesn't track, such as sesame | Kept in the profile, with a warning that the menu can't confirm it |
| One user reaching another's data | Every query filters by the user in the token. Another user's order looks the same as a missing one |
| Stolen passwords | Only password hashes are stored |

We don't search descriptions for "bad words", because attackers can always rephrase. Leaving the text out removes the risk.

## How Genie decides to ask or act

- A dish, a cuisine or a clear limit is enough to act: search, add to the cart and preview.
- With nothing to go on ("something nice"), Genie asks one question.
- If something breaks the diet or can't be found, Genie says so and offers an alternative.

This part is in the prompt, because a wrong guess only costs one more message. Anything that costs money or affects health is in code.

## Main trade-offs

| Choice | Why | Cost |
|---|---|---|
| Our own agent loop, no LangGraph | One loop with 8 tools is short and easy to explain | A complex flow with many branches would need more structure |
| Genie calls our own `/mcp` | It is tested through the same path as every other assistant | A little extra work per tool call |
| One restaurant per cart | Each order has one kitchen, one ETA and one status | Food from two restaurants needs two orders |
| Order status is calculated from the time since ordering | No background job, and it survives restarts | Real kitchens would need stored updates |
| Live status checks the database every 3 seconds per open order | Simple, and enough for a demo | Many users would need Postgres `LISTEN/NOTIFY` or Redis |
| Every address uses its city's centre | The dataset has no maps, so distances need a fixed point | ETAs are the same for everyone in a city |
| The limit is read from messages with patterns | Predictable and testable | Unusual wording still depends on the AI |
| Voice uses the browser's own speech features | No extra API or cost | Not available in Firefox |
| Rate limits are kept in memory | No extra service | They reset on restart and work for one server only |

## With more time

- Store order status changes from a real kitchen, and push them instead of polling.
- Look up real addresses for exact ETAs.
- Run the evals automatically before each deploy.
