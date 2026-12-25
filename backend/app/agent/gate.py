"""Checks on the user's own words. Code, not the LLM, applies them.

The "yes" check decides whether the user has confirmed an order.
place_order goes through only if:
1. the confirmation id was created in an earlier turn, so the user has seen that preview, and
2. the user's latest message says yes.

The spending limit is read from messages such as "a dessert under 150". It stays until the user
gives a new one, says there is no limit, or places an order.
"""

import re
from collections.abc import Iterable

from google.genai import types

YES_WORDS = frozenset(
    [
        "yes",
        "yeah",
        "yep",
        "yup",
        "sure",
        "ok",
        "okay",
        "confirm",
        "confirmed",
        "proceed",
        "ahead",
        "place",
        "haan",
        "haa",
        "han",
        "ji",
        "theek",
        "thik",
        "kar",
        "kardo",
        "हाँ",
        "हां",
        "👍",
    ]
)
NO_WORDS = frozenset(
    ["no", "nope", "not", "don't", "dont", "wait", "stop", "cancel", "nahi", "nahin", "mat", "नहीं"]
)

AMOUNT = r"(?:₹|rs\.?|inr)?\s*(\d[\d,]*)\b"
# "within 30 minutes" is a time and "under 200 each" is not a total, so neither is a limit.
NOT_A_TOTAL = r"(?!\s*(?:min|hour|hr|km|each|per\b|people))"
LIMIT_PATTERNS = [
    re.compile(
        r"\b(?:under|below|within|less than|up ?to|at most|max(?:imum)?|budget|limit)"
        rf"(?:\s+(?:is|of|to))?\s*{AMOUNT}{NOT_A_TOTAL}"
    ),
    re.compile(
        rf"{AMOUNT}\s*(?:rs|rupees|rupaye)?\s*(?:ke (?:andar|under|niche|neeche)|se kam|tak)\b"
    ),
    re.compile(r"^\s*(?:₹|rs\.?)?\s*(\d{3,5})\s*$"),  # only a number, as an answer to Genie
]
NO_LIMIT = re.compile(r"\b(?:no|without a|remove the|ignore the) (?:limit|budget)\b|\bany price\b")


def says_yes(message: str) -> bool:
    """Any "no" word wins, because asking again is safer than a wrong order."""
    words = set(re.findall(r"[^\s.,!?;:]+", message.lower().replace("’", "'")))
    return bool(words & YES_WORDS) and not words & NO_WORDS


def previewed_ids(history: Iterable[types.Content]) -> set[str]:
    """Every confirmation id that tools returned in these messages."""
    ids = set()
    for content in history:
        for part in content.parts or []:
            if part.function_response:
                result = (part.function_response.response or {}).get("result") or {}
                ids.add(result.get("confirmation_id"))
    return ids - {None}


def may_place_order(
    confirmation_id: object, message: str, earlier_history: Iterable[types.Content]
) -> bool:
    return says_yes(message) and confirmation_id in previewed_ids(earlier_history)


def spending_limit(history: Iterable[types.Content]) -> int | None:
    """The limit that applies now, going through the conversation from oldest to newest."""
    limit = None
    for content in history:
        for part in content.parts or []:
            if part.function_response:
                result = (part.function_response.response or {}).get("result") or {}
                if result.get("result") == "PLACED":
                    limit = None  # the next order starts fresh
            elif content.role == "user" and part.text:
                limit = _read_limit(part.text.lower(), limit)
    return limit


def _read_limit(message: str, current: int | None) -> int | None:
    if NO_LIMIT.search(message):
        return None
    for pattern in LIMIT_PATTERNS:
        if match := pattern.search(message):
            return int(match[1].replace(",", ""))
    return current
