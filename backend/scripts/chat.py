"""Talk to Genie in the terminal. Needs a running server.

Run from the backend folder:
    python scripts/chat.py                              chat with http://localhost:8000
    python scripts/chat.py --url https://...            chat with the live site
    python scripts/chat.py --say "a dosa" --say "yes"   send these messages, then stop
"""

import argparse
import json
from uuid import uuid4

import httpx2


def print_event(event: dict) -> None:
    match event["type"]:
        case "text":
            print(event["text"], end="", flush=True)
        case "tool_call":
            print(f"\n  > {event['name']} {json.dumps(event['arguments'], ensure_ascii=False)}")
        case "tool_result":
            outcome = event.get("error") or json.dumps(event["result"], ensure_ascii=False)
            print(f"    {outcome[:160]}")
        case "error":
            print(f"\n[error] {event['message']}")
        case "done":
            print(f"\n  ({event['tool_calls']} tool calls, {event['input_tokens']} tokens in)")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--diet", default="veg")
    parser.add_argument("--allergens", default="peanut", help="comma separated, or empty")
    parser.add_argument("--city", default="Bengaluru")
    parser.add_argument("--budget", type=int)
    parser.add_argument("--say", action="append", help="send this message (can be repeated)")
    options = parser.parse_args()

    profile = {
        "diet": options.diet,
        "allergens": [a for a in options.allergens.split(",") if a],
        "city": options.city,
        "budget": options.budget,
    }
    with httpx2.Client(base_url=options.url, timeout=120) as http:
        response = http.post("/api/eval/token", json=profile)
        response.raise_for_status()
        http.headers["Authorization"] = f"Bearer {response.json()['token']}"
        conversation_id = str(uuid4())

        for message in options.say or iter(lambda: input("\nYou: "), ""):
            if options.say:
                print(f"\nYou: {message}")
            print("Genie: ", end="")
            body = {"message": message, "conversation_id": conversation_id}
            with http.stream("POST", "/api/chat", json=body) as stream:
                stream.raise_for_status()
                for line in stream.iter_lines():
                    if line.startswith("data: "):
                        print_event(json.loads(line[6:]))


if __name__ == "__main__":
    main()
