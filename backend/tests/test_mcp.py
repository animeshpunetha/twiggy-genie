"""The MCP tools, called over HTTP the way an MCP client calls them."""

import pytest
from sqlalchemy import select

from app.db.models import Confirmation, Dish, Restaurant, utc_now

HEADERS = {
    "Accept": "application/json, text/event-stream",
    "MCP-Protocol-Version": "2025-06-18",
}
TOOL_NAMES = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}


def send(client, method: str, params: dict | None = None, headers: dict | None = None):
    body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}
    return client.post("/mcp", json=body, headers=HEADERS | (headers or {}))


class Assistant:
    """An MCP client logged in as one user."""

    def __init__(self, shopper):
        self.shopper = shopper

    def raw(self, tool: str, **arguments) -> dict:
        params = {"name": tool, "arguments": arguments}
        response = send(self.shopper.client, "tools/call", params, self.shopper.headers)
        assert response.status_code == 200, response.text
        return response.json()["result"]

    def call(self, tool: str, **arguments) -> dict:
        result = self.raw(tool, **arguments)
        assert not result.get("isError"), result
        return result["structuredContent"]

    def error(self, tool: str, **arguments) -> str:
        result = self.raw(tool, **arguments)
        assert result.get("isError"), result
        return result["content"][0]["text"]


@pytest.fixture
def new_assistant(new_shopper):
    return lambda *args, **options: Assistant(new_shopper(*args, **options))


@pytest.fixture
def assistant(new_assistant):
    """Has one ₹343 dosa in the cart and no budget."""
    user = new_assistant()
    user.call("add_to_cart", dish_id="D0001")
    return user


@pytest.mark.parametrize("token", [None, "", "fake", "a.b.c"])
def test_every_request_needs_a_valid_token(client, token):
    headers = {} if token is None else {"Authorization": f"Bearer {token}"}
    assert send(client, "tools/list", headers=headers).status_code == 401


def test_tools_have_typed_schemas(client, new_shopper):
    tools = send(client, "tools/list", headers=new_shopper().headers).json()["result"]["tools"]
    assert {tool["name"] for tool in tools} == TOOL_NAMES
    for tool in tools:
        assert tool["description"]
        assert tool["inputSchema"]["type"] == "object"
        assert tool["outputSchema"]["properties"]
    place_order = next(tool for tool in tools if tool["name"] == "place_order")
    assert place_order["inputSchema"]["required"] == ["confirmation_id"]


def test_full_order(new_assistant):
    user = new_assistant("veg", ["peanut"], budget=500)
    found = user.call(
        "search_restaurants", cuisine="south indian", max_price=300, max_eta_minutes=30, min_spice=4
    )
    dish = found["restaurants"][0]["top_dishes"][0]
    assert dish["price"] <= 300 and dish["eta_minutes"] <= 30 and dish["spice_level"] >= 4

    user.call("add_to_cart", dish_id=dish["id"])
    assert user.call("view_cart")["total"] == dish["price"]
    preview = user.call("preview_order", max_total=300)
    placed = user.call("place_order", confirmation_id=preview["confirmation_id"])
    assert placed["result"] == "PLACED"

    order_id = placed["order"]["id"]
    assert user.call("track_order", order_id=order_id)["status"] == "PLACED"
    assert user.call("cancel_order", order_id=order_id)["status"] == "CANCELLED"


def test_missing_or_made_up_confirmation(assistant):
    assert "confirmation_id" in assistant.error("place_order")
    assert "CONFIRMATION_INVALID" in assistant.error("place_order", confirmation_id="yes")
    assert assistant.shopper.get("/orders").json() == []


def test_expired_confirmation(assistant, session):
    confirmation_id = assistant.call("preview_order")["confirmation_id"]
    session.get(Confirmation, confirmation_id).expires_at = utc_now()
    session.commit()
    error = assistant.error("place_order", confirmation_id=confirmation_id)
    assert "CONFIRMATION_EXPIRED" in error


def test_reused_confirmation(assistant):
    confirmation_id = assistant.call("preview_order")["confirmation_id"]
    assistant.call("place_order", confirmation_id=confirmation_id)
    assistant.call("add_to_cart", dish_id="D0001")
    error = assistant.error("place_order", confirmation_id=confirmation_id)
    assert "CONFIRMATION_USED" in error


def test_users_are_kept_apart(assistant, new_assistant):
    stranger = new_assistant()
    assert stranger.call("view_cart")["items"] == []
    stranger.call("add_to_cart", dish_id="D0001")

    confirmation_id = assistant.call("preview_order")["confirmation_id"]
    stolen = stranger.error("place_order", confirmation_id=confirmation_id)
    assert "CONFIRMATION_INVALID" in stolen

    order = assistant.call("place_order", confirmation_id=confirmation_id)["order"]
    assert "ORDER_NOT_FOUND" in stranger.error("track_order", order_id=order["id"])
    assert "ORDER_NOT_FOUND" in stranger.error("cancel_order", order_id=order["id"])


def test_above_2000_needs_a_second_yes(assistant):
    assistant.call("add_to_cart", dish_id="D0001", quantity=6, mode="set")
    preview = assistant.call("preview_order")
    first = assistant.call("place_order", confirmation_id=preview["confirmation_id"])
    assert (first["result"], first["order"]) == ("RECONFIRMATION_REQUIRED", None)
    second = assistant.call("place_order", confirmation_id=first["confirmation_id"])
    assert second["result"] == "PLACED"


def test_budget_trap(assistant):
    assert "TOTAL_ABOVE_LIMIT" in assistant.error("preview_order", max_total=300)


def test_unsafe_dishes_are_refused(new_assistant, session):
    def dish_named(name: str) -> str:
        return session.scalars(
            select(Dish.id)
            .join(Dish.restaurant)
            .where(Dish.name.startswith(name), Restaurant.city == "Bengaluru", Restaurant.is_open)
        ).first()

    allergic = new_assistant(allergens=["peanuts"])
    assert "ALLERGEN_BLOCKED" in allergic.error("add_to_cart", dish_id=dish_named("Vada Pav"))
    vegetarian = new_assistant("veg")
    assert "DIET_BLOCKED" in vegetarian.error("add_to_cart", dish_id=dish_named("Butter Chicken"))


def test_descriptions_never_reach_the_assistant(new_assistant, session):
    """Some descriptions hold prompt injections, so no tool may return any of them."""
    user = new_assistant()
    for restaurant in session.scalars(select(Restaurant)):
        menu = str(user.raw("get_menu", restaurant_id=restaurant.id))
        assert restaurant.description not in menu


def test_crashes_do_not_leak_details(assistant, monkeypatch):
    def crash(*_):
        raise RuntimeError("secret database detail")

    monkeypatch.setattr("app.services.cart.view_cart", crash)
    assert "secret" not in assistant.error("view_cart")
