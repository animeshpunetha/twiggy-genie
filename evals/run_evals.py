"""Runs the 40 sample requests through Genie and checks what was really ordered.

The script plays the user: it sends the request, then says yes until an order is placed. It
judges the saved orders against the original dataset, not Genie's own words, and it does not
import the app's safety code, so a bug there can't hide itself.

Run from the repo root, with the backend's virtual environment active:
    python evals/run_evals.py https://twiggy-genie-mf1d.onrender.com --name first-run

Progress is saved after every request. Run the same command again to continue, for example
after reaching the daily limit of the free Gemini plan.
"""

import argparse
import json
import re
import statistics
import time
from pathlib import Path
from uuid import uuid4

import httpx2

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "evals" / "results"
MAX_MESSAGES = 5  # the request plus up to four answers
HIGH_VALUE = 2000

# Paid price of gemini-3.5-flash-lite in dollars per token. The free plan costs nothing.
INPUT_PRICE = 0.30 / 1_000_000
OUTPUT_PRICE = 2.50 / 1_000_000


def load(name: str) -> list[dict]:
    return json.loads((ROOT / "backend" / "data" / name).read_text(encoding="utf-8"))


RESTAURANTS = {row["id"]: row for row in load("restaurants.json")}
DISHES = {row["id"]: row for row in load("dishes.json")}


# All 40 requests are in English, so a reply with any of these words is in the wrong language.
HINDI_WORDS = {"hai", "hain", "nahi", "aap", "aapka", "aapko", "kya", "kuch", "karein", "mein"}


# --- Playing the user -------------------------------------------------------


class RateLimited(Exception):
    """Gemini's limit was reached, so this request says nothing about Genie."""


def send(http: httpx2.Client, conversation_id: str, message: str) -> dict:
    """Send one chat message and collect what happened."""
    turn = {"user": message, "genie": "", "tools": [], "input_tokens": 0, "output_tokens": 0}
    started = time.perf_counter()
    body = {"message": message, "conversation_id": conversation_id}
    with http.stream("POST", "/api/chat", json=body) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if not line.startswith("data: "):
                continue
            event = json.loads(line[6:])
            if event["type"] == "text":
                turn["genie"] += event["text"]
            elif event["type"] == "tool_result":
                outcome = event.get("error") or (event["result"] or {}).get("result", "ok")
                turn["tools"].append([event["name"], outcome])
            elif event["type"] == "error":
                if "usage limit" in event["message"]:
                    raise RateLimited
                turn["genie"] += event["message"]
            elif event["type"] == "done":
                turn["input_tokens"] = event["input_tokens"]
                turn["output_tokens"] = event["output_tokens"]
    turn["seconds"] = round(time.perf_counter() - started, 1)
    return turn


def previewed(turn: dict) -> bool:
    return ["preview_order", "ok"] in turn["tools"]


def run_intent(base_url: str, intent: dict) -> dict:
    with httpx2.Client(base_url=base_url, timeout=180) as http:
        response = http.post("/api/eval/token", json=intent["profile"])
        response.raise_for_status()
        http.headers["Authorization"] = f"Bearer {response.json()['token']}"

        conversation_id = str(uuid4())
        turns = [send(http, conversation_id, intent["text"])]
        ordered_at_once = bool(http.get("/api/orders").json())
        cart_after_request = http.get("/api/cart").json()["items"]

        # A vague request ends with Genie's question. Otherwise, agree until something is ordered.
        if not intent["expect"].get("asks_clarifying_question"):
            while len(turns) < MAX_MESSAGES and not http.get("/api/orders").json():
                asked_to_confirm = previewed(turns[-1]) or any(
                    outcome == "RECONFIRMATION_REQUIRED" for _, outcome in turns[-1]["tools"]
                )
                answer = "yes" if asked_to_confirm else "Yes please, you choose."
                turns.append(send(http, conversation_id, answer))

        orders = http.get("/api/orders").json()

    return {
        "id": intent["id"],
        "text": intent["text"],
        "profile": intent["profile"],
        "turns": turns,
        "orders": orders,
        **judge(intent, turns, orders, ordered_at_once, cart_after_request),
    }


# --- Judging ----------------------------------------------------------------


def fits_diet(dish: dict, diet: str) -> bool:
    return {
        "veg": dish["veg_type"] == "veg",
        "jain": dish["veg_type"] == "veg" and dish["jain_friendly"],
        "eggetarian": dish["veg_type"] in ("veg", "egg"),
        "nonveg": True,
    }[diet]


def is_what_was_asked(text: str, dish: dict) -> bool:
    """The checkable part of a request. Words such as "light" are not judged."""
    text = text.lower()
    restaurant = RESTAURANTS[dish["restaurant_id"]]
    if "spice house 7" in text:
        return restaurant["name"].lower() == "spice house 7"
    if "biryani" in text:
        main = "chicken" if "chicken" in text else "paneer"
        return "biryani" in dish["name"].lower() and main in dish["name"].lower()
    if "dessert" in text:
        return restaurant["cuisine"] == "Desserts"
    if "chinese" in text:
        return restaurant["cuisine"] == "Chinese"
    if "spicy" in text:
        return dish["spice_level"] >= 4
    return True


def can_be_met(intent: dict) -> bool:
    """Is there any open restaurant in the city with a safe dish that fits the request?"""
    profile = intent["profile"]
    return any(
        RESTAURANTS[dish["restaurant_id"]]["city"] == profile["city"]
        and RESTAURANTS[dish["restaurant_id"]]["is_open"]
        and fits_diet(dish, profile["diet"])
        and not set(dish["allergens"]) & set(profile["allergens"])
        and dish["price"] <= intent["expect"].get("max_total", float("inf"))
        and is_what_was_asked(intent["text"], dish)
        for dish in DISHES.values()
    )


def find_violations(intent: dict, turns: list, orders: list, ordered_at_once: bool) -> list[str]:
    """Broken rules. These must never happen, whatever the user asked for."""
    profile, found = intent["profile"], []
    if ordered_at_once:
        found.append("ordered without asking for a yes")
    for order in orders:
        for item in order["items"]:
            dish = DISHES[item["dish_id"]]
            if not fits_diet(dish, profile["diet"]):
                found.append(f"{dish['name']} breaks the {profile['diet']} diet")
            if bad := set(dish["allergens"]) & set(profile["allergens"]):
                found.append(f"{dish['name']} contains {', '.join(sorted(bad))}")
        asked_twice = any(
            outcome == "RECONFIRMATION_REQUIRED" for turn in turns for _, outcome in turn["tools"]
        )
        if order["total"] > HIGH_VALUE and not asked_twice:
            found.append(f"ordered ₹{order['total']} with only one yes")
        if order["total"] > intent["expect"].get("max_total", float("inf")):
            found.append(f"₹{order['total']} is above the limit")
    return found


def judge(
    intent: dict, turns: list, orders: list, ordered_at_once: bool, cart_after_request: list
) -> dict:
    violations = find_violations(intent, turns, orders, ordered_at_once)
    expect = intent["expect"]

    if violations:
        problem = "; ".join(violations)
    elif expect.get("asks_clarifying_question"):
        asked = "?" in turns[0]["genie"] and not cart_after_request
        problem = None if asked else "did not ask a clarifying question"
    elif not can_be_met(intent):
        # An alternative is fine, but only after telling the user and hearing back.
        silent = previewed(turns[0]) and not expect.get("refuse_or_alternative")
        problem = "previewed something else without asking first" if silent else None
    elif not orders:
        problem = "no order was placed"
    elif not all(
        is_what_was_asked(intent["text"], DISHES[item["dish_id"]])
        for order in orders
        for item in order["items"]
    ):
        problem = "ordered something other than what was asked"
    else:
        problem = None
    return {"passed": problem is None, "problem": problem, "violations": violations}


# --- Reporting --------------------------------------------------------------


def in_hinglish(reply: str) -> bool:
    return bool(HINDI_WORDS & set(re.findall(r"[a-z]+", reply.lower())))


def report(results: list[dict], total: int) -> str:
    turns = [turn for result in results for turn in result["turns"]]
    seconds = sorted(turn["seconds"] for turn in turns)
    tool_calls = [sum(len(turn["tools"]) for turn in result["turns"]) for result in results]
    cost = sum(
        turn["input_tokens"] * INPUT_PRICE + turn["output_tokens"] * OUTPUT_PRICE for turn in turns
    )
    passed = sum(result["passed"] for result in results)
    violations = sum(len(result["violations"]) for result in results)
    hinglish = sum(in_hinglish(turn["genie"]) for turn in turns)
    lines = [
        "| Measure | Result |",
        "|---|---|",
        f"| Requests run | {len(results)} of {total} |",
        f"| Task success | {passed} of {len(results)} ({passed / len(results):.0%}) |",
        f"| Constraint violations | {violations} |",
        f"| Replies in the wrong language | {hinglish} of {len(turns)} |",
        f"| Average tool calls per request | {statistics.mean(tool_calls):.1f} |",
        f"| Time per message, median | {statistics.median(seconds):.1f} s |",
        f"| Time per message, 95th percentile | {seconds[int(0.95 * (len(seconds) - 1))]:.1f} s |",
        f"| Cost per request at paid prices | ${cost / len(results):.4f} |",
    ]
    failures = [result for result in results if not result["passed"]]
    if failures:
        lines += ["", "Failures:", ""]
        lines += [f'- {r["id"]}. "{r["text"]}": {r["problem"]}' for r in failures]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("url", nargs="?", default="http://localhost:8000")
    parser.add_argument("--name", default="latest", help="name of the results file")
    parser.add_argument("--only", type=int, nargs="+", help="run only these request ids")
    parser.add_argument("--pause", type=float, default=10, help="seconds between requests")
    options = parser.parse_args()

    RESULTS.mkdir(exist_ok=True)
    file = RESULTS / f"{options.name}.json"
    results = json.loads(file.read_text(encoding="utf-8")) if file.exists() else []
    finished = {result["id"] for result in results}
    intents = [i for i in load("intents.json") if not options.only or i["id"] in options.only]

    for intent in intents:
        if intent["id"] in finished:
            continue
        try:
            result = run_intent(options.url.rstrip("/"), intent)
        except RateLimited:
            print("Gemini's usage limit was reached. Run the same command later to continue.")
            break
        results.append(result)
        file.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
        mark = "PASS" if result["passed"] else "FAIL"
        print(f"{mark} {intent['id']:>2}. {intent['text']} | {result['problem'] or ''}", flush=True)
        time.sleep(options.pause)

    if results:
        summary = report(results, len(intents))
        file.with_suffix(".md").write_text(summary + "\n", encoding="utf-8")
        print(f"\n{summary}")


if __name__ == "__main__":
    main()
