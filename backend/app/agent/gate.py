"""The "yes" check. Code, not the LLM, decides whether the user has confirmed an order.

place_order goes through only if:
1. the confirmation id was created in an earlier turn, so the user has seen that preview, and
2. the user's latest message says yes.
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
