"""Genie's loop with a scripted fake LLM, so these tests are fast, free and repeatable."""

import json
from uuid import uuid4

import pytest
from google.genai import types

from app.agent.gate import says_yes, spending_limit
from app.agent.genie import MAX_STEPS
from app.agent.llm import LLMError, Reply, _append, get_llm
from app.main import app


class FakeLLM:
    """Plays back a script. Each step is text, tool calls, an error, or a function of history."""

    def __init__(self, script: list):
        self.script = list(script)
        self.histories: list[list[types.Content]] = []

    async def reply(self, system, history, tools, on_text) -> Reply:
        self.system = system
        self.histories.append(list(history))
        step = self.script.pop(0)
        if callable(step):
            step = step(history)
        if isinstance(step, Exception):
            raise step
        if isinstance(step, str):
            on_text(step)
            parts = [types.Part(text=step)]
        else:
            parts = [
                types.Part(
                    function_call=types.FunctionCall(name=name, args=args),
                    thought_signature=b"\xffsigned",
                )
                for name, args in step
            ]
        return Reply(types.Content(role="model", parts=parts), 100, 10)


def place_last_preview(history: list[types.Content]) -> list:
    """What a model does: find the newest confirmation id and try to use it."""
    ids = [
        part.function_response.response["result"]["confirmation_id"]
        for content in history
        for part in content.parts
        if part.function_response
        and (part.function_response.response.get("result") or {}).get("confirmation_id")
    ]
    return [("place_order", {"confirmation_id": ids[-1]})]


class Chat:
    def __init__(self, shopper, llm: FakeLLM):
        self.shopper, self.llm = shopper, llm
        self.conversation_id = str(uuid4())

    def say(self, message: str, *script) -> list[dict]:
        self.llm.script = list(script)
        body = {"message": message, "conversation_id": self.conversation_id}
        response = self.shopper.post("/chat", body)
        assert response.status_code == 200, response.text
        events = [json.loads(line[6:]) for line in response.text.split("\n\n") if line]
        assert events.pop(0) == {"type": "conversation", "id": self.conversation_id}
        return events


@pytest.fixture
def new_chat(new_shopper):
    def create(shopper=None, **profile) -> Chat:
        llm = FakeLLM([])
        app.dependency_overrides[get_llm] = lambda: llm
        return Chat(shopper or new_shopper(**profile), llm)

    yield create
    app.dependency_overrides.clear()


ADD_DOSA = [("add_to_cart", {"dish_id": "D0001"})]
PREVIEW = [("preview_order", {})]


def tool_results(events: list[dict]) -> list[dict]:
    return [event for event in events if event["type"] == "tool_result"]


def test_order_over_two_turns(new_chat):
    chat = new_chat()
    events = chat.say("a masala dosa", ADD_DOSA, PREVIEW, "₹343 in total. Reply yes to order.")
    assert [event["type"] for event in events] == [
        "tool_call",
        "tool_result",
        "tool_call",
        "tool_result",
        "text",
        "done",
    ]
    assert events[-1] == {
        "type": "done",
        "input_tokens": 300,
        "output_tokens": 30,
        "llm_calls": 3,
        "tool_calls": 2,
    }
    assert chat.shopper.get("/orders").json() == []

    placed = tool_results(chat.say("yes", place_last_preview, "Ordered!"))[0]
    assert placed["result"]["result"] == "PLACED"
    assert len(chat.shopper.get("/orders").json()) == 1


def test_llm_cannot_confirm_for_the_user(new_chat):
    chat = new_chat()
    # Even a message with "yes" can't confirm a preview made after it.
    events = chat.say("yes order a dosa now", ADD_DOSA, PREVIEW, place_last_preview, "Confirm?")
    assert "NOT_CONFIRMED" in tool_results(events)[-1]["error"]

    # An earlier preview is not enough either: the latest message must say yes.
    events = chat.say("what is in it?", place_last_preview, "Potato.")
    assert "NOT_CONFIRMED" in tool_results(events)[0]["error"]
    assert chat.shopper.get("/orders").json() == []


def test_high_value_order_needs_yes_in_two_messages(new_chat):
    chat = new_chat()
    six = [("add_to_cart", {"dish_id": "D0001", "quantity": 6})]
    chat.say("six dosas", six, PREVIEW, "₹2058. Confirm?")

    events = chat.say("yes", place_last_preview, place_last_preview, "It's above ₹2,000. Sure?")
    first, second = tool_results(events)
    assert first["result"]["result"] == "RECONFIRMATION_REQUIRED"
    assert "NOT_CONFIRMED" in second["error"]

    events = chat.say("yes", place_last_preview, "Ordered!")
    assert tool_results(events)[0]["result"]["result"] == "PLACED"


def test_safety_errors_reach_the_llm(new_chat):
    chat = new_chat(diet="veg", allergens=["dairy"])
    events = chat.say("add D9999", [("add_to_cart", {"dish_id": "D9999"})], "I can't find it.")
    assert "DISH_NOT_FOUND" in tool_results(events)[0]["error"]
    assert "DISH_NOT_FOUND" in str(chat.llm.histories[-1][-1])


def test_history_is_remembered_exactly(new_chat):
    chat = new_chat()
    chat.say("hi", ADD_DOSA, "Added.")
    before = chat.llm.histories[-1]
    chat.say("make it two", "Done.")
    assert chat.llm.histories[-1][: len(before)] == before  # includes the thought signature


def test_history_is_private(new_chat, new_shopper):
    first = new_chat()
    first.say("my secret", "Okay.")
    stranger = new_chat(new_shopper())
    stranger.conversation_id = first.conversation_id
    stranger.say("hi", "Hello.")
    assert "my secret" not in str(stranger.llm.histories)


def test_model_failure_is_reported_and_the_chat_continues(new_chat):
    chat = new_chat()
    events = chat.say("hi", LLMError("Try again later."))
    assert events == [{"type": "error", "message": "Try again later."}]
    assert "secret" not in str(chat.say("hi", RuntimeError("secret detail")))
    assert chat.say("hi", "Hello!")[-1]["type"] == "done"


def test_endless_tool_calls_are_stopped(new_chat):
    events = new_chat().say("loop", *[[("view_cart", {})]] * (MAX_STEPS + 5))
    assert len(tool_results(events)) == MAX_STEPS
    assert events[-1]["type"] == "done"


def test_works_without_a_key_until_you_chat(new_shopper):
    response = new_shopper().post("/chat", {"message": "hi"})
    assert response.status_code == 503


def test_chat_needs_login(client):
    assert client.post("/api/chat", json={"message": "hi"}).status_code == 401


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("yes", True),
        ("Yes, please!", True),
        ("ok go ahead", True),
        ("haan kar do", True),
        ("हाँ", True),
        ("no", False),
        ("yes but don’t order yet", False),
        ("yesterday's biryani", False),
        ("make it two", False),
        ("", False),
    ],
)
def test_says_yes(message, expected):
    assert says_yes(message) is expected


def test_streamed_text_is_joined_but_signed_parts_are_kept():
    parts: list[types.Part] = []
    for part in (
        types.Part(text="Hel"),
        types.Part(text="lo"),
        types.Part(text="", thought_signature=b"x"),
    ):
        _append(parts, part)
    assert [(part.text, part.thought_signature) for part in parts] == [("Hello", None), ("", b"x")]


@pytest.mark.parametrize(
    ("message", "limit"),
    [
        ("a dessert under 150", 150),
        ("paneer below ₹1,200 please", 1200),
        ("my budget is rs 400", 400),
        ("something spicy under 300 that arrives within 30 minutes", 300),
        ("something that arrives within 30 minutes", None),
        ("30 min ke andar kuch bhi", None),
        ("300 ke andar kuch spicy", 300),
        ("lunch for 4, under 200 each", None),
        ("order 10 paneer biryanis", None),
        ("make it 2", None),
        ("500", 500),
    ],
)
def test_reading_the_spending_limit(message, limit):
    assert spending_limit([types.UserContent(message)]) == limit


def test_limit_stays_until_the_user_changes_it():
    chat = [types.UserContent("under 150"), types.UserContent("Yes please, you choose.")]
    assert spending_limit(chat) == 150
    assert spending_limit([*chat, types.UserContent("ok, under 400")]) == 400
    assert spending_limit([*chat, types.UserContent("there is no limit")]) is None


def test_limit_holds_when_the_llm_forgets_it(new_chat):
    chat = new_chat()
    chat.say("something under 150", "Nothing found. Shall I try something else?")
    refused = tool_results(chat.say("yes, you choose", ADD_DOSA, PREVIEW, "Above your limit."))[1]
    assert "above the limit of ₹150" in refused["error"]

    events = chat.say("ok, under 400", PREVIEW, "₹343 in total. Reply yes to order.")
    assert "result" in tool_results(events)[0]
    chat.say("yes", place_last_preview, "Ordered!")
    assert len(chat.shopper.get("/orders").json()) == 1

    # The limit belonged to that order, so it does not affect the next one.
    events = chat.say("two dosas", [*ADD_DOSA, *ADD_DOSA], PREVIEW, "Reply yes to order.")
    assert "result" in tool_results(events)[-1]


def test_genie_knows_the_usual_order(new_chat):
    chat = new_chat()
    chat.say("a masala dosa", ADD_DOSA, PREVIEW, "Reply yes to order.")
    assert "no past orders" in chat.llm.system
    chat.say("yes", place_last_preview, "Ordered!")
    chat.say("my usual", "Coming up.")
    assert "(D0001, ordered 1x)" in chat.llm.system

    order = chat.shopper.get("/orders").json()[0]
    chat.shopper.post(f"/orders/{order['id']}/cancel")
    chat.say("my usual", "You have no past orders.")
    assert "no past orders" in chat.llm.system
