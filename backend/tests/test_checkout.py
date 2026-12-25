import json
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from sqlalchemy import update

from app.db.models import Confirmation, Order, Restaurant, utc_now
from app.db.session import engine
from tests.conftest import error_code


@pytest.fixture
def shopper(new_shopper):
    """Has one ₹343 dosa in the cart and no budget."""
    user = new_shopper()
    user.add("D0001")
    return user


def test_order_happy_path(shopper):
    placed = shopper.place(shopper.preview()["confirmation_id"]).json()
    assert placed["result"] == "PLACED"
    assert (placed["order"]["status"], placed["order"]["total"]) == ("PLACED", 343)
    assert shopper.get("/cart").json()["items"] == []
    assert shopper.get(f"/orders/{placed['order']['id']}").json()["status"] == "PLACED"


def test_preview_alone_orders_nothing(shopper):
    shopper.preview()
    assert shopper.get("/orders").json() == []


@pytest.mark.parametrize("fake", ["", "fake", "yes", "None"])
def test_made_up_confirmation(shopper, fake):
    assert error_code(shopper.place(fake)) == "CONFIRMATION_INVALID"


def test_missing_confirmation(shopper):
    assert shopper.post("/orders").status_code == 422


def test_confirmation_works_once(shopper):
    confirmation_id = shopper.preview()["confirmation_id"]
    shopper.place(confirmation_id)
    shopper.add("D0001")
    assert error_code(shopper.place(confirmation_id)) == "CONFIRMATION_USED"


def test_expired_confirmation(shopper, session):
    confirmation_id = shopper.preview()["confirmation_id"]
    session.get(Confirmation, confirmation_id).expires_at = utc_now() - timedelta(seconds=1)
    session.commit()
    assert error_code(shopper.place(confirmation_id)) == "CONFIRMATION_EXPIRED"


def test_someone_elses_confirmation(shopper, new_shopper):
    thief = new_shopper()
    thief.add("D0001")
    assert error_code(thief.place(shopper.preview()["confirmation_id"])) == "CONFIRMATION_INVALID"


def test_cart_changed_after_preview(shopper):
    confirmation_id = shopper.preview()["confirmation_id"]
    shopper.add("D0001")
    assert error_code(shopper.place(confirmation_id)) == "CART_CHANGED"


def test_address_changed_after_preview(shopper):
    confirmation_id = shopper.preview()["confirmation_id"]
    profile = {"city": "Bengaluru", "diet": "nonveg", "address": "221B Baker Street"}
    shopper.put("/profile", profile)
    assert error_code(shopper.place(confirmation_id)) == "CART_CHANGED"


def test_diet_changed_after_preview(new_shopper, session):
    shopper = new_shopper("veg")
    shopper.add("D0001")
    confirmation_id = shopper.preview()["confirmation_id"]
    shopper.put("/profile", {"city": "Bengaluru", "diet": "jain"})
    assert error_code(shopper.place(confirmation_id)) == "DIET_BLOCKED"


def test_restaurant_closes_after_preview(shopper, session):
    confirmation_id = shopper.preview()["confirmation_id"]
    try:
        session.execute(update(Restaurant).where(Restaurant.id == "R001").values(is_open=False))
        session.commit()
        assert error_code(shopper.place(confirmation_id)) == "RESTAURANT_CLOSED"
    finally:
        session.execute(update(Restaurant).where(Restaurant.id == "R001").values(is_open=True))
        session.commit()


def test_empty_cart(new_shopper):
    assert error_code(new_shopper().post("/orders/preview")) == "CART_EMPTY"


@pytest.mark.parametrize(("quantity", "budget"), [(6, None), (2, 500), (6, 500)])
def test_costly_order_needs_a_second_yes(new_shopper, quantity, budget):
    """Above ₹2,000 or above the user's own budget."""
    shopper = new_shopper(budget=budget)
    shopper.add("D0001", quantity)
    preview = shopper.preview()
    assert preview["requires_reconfirmation"] and preview["warnings"]

    first = shopper.place(preview["confirmation_id"]).json()
    assert first["result"] == "RECONFIRMATION_REQUIRED"
    assert shopper.get("/orders").json() == []

    # Repeating the first id does not get around the second question.
    assert error_code(shopper.place(preview["confirmation_id"])) == "CONFIRMATION_USED"
    assert shopper.place(first["confirmation_id"]).json()["result"] == "PLACED"


def test_max_total_is_enforced(shopper):
    refused = shopper.post("/orders/preview", {"max_total": 300})
    assert error_code(refused) == "TOTAL_ABOVE_LIMIT"
    assert shopper.preview(max_total=343)["cart"]["total"] == 343


def test_cancel_early_but_not_late(shopper, session):
    order = shopper.place(shopper.preview()["confirmation_id"]).json()["order"]
    assert shopper.post(f"/orders/{order['id']}/cancel").json()["status"] == "CANCELLED"
    assert error_code(shopper.post(f"/orders/{order['id']}/cancel")) == "CANNOT_CANCEL"

    shopper.add("D0001")
    late = shopper.place(shopper.preview()["confirmation_id"]).json()["order"]
    session.get(Order, late["id"]).placed_at = utc_now() - timedelta(seconds=65)
    session.commit()
    assert shopper.get(f"/orders/{late['id']}").json()["status"] == "PREPARING"
    assert error_code(shopper.post(f"/orders/{late['id']}/cancel")) == "CANNOT_CANCEL"


def test_orders_are_private(shopper, new_shopper):
    order = shopper.place(shopper.preview()["confirmation_id"]).json()["order"]
    stranger = new_shopper()
    assert error_code(stranger.get(f"/orders/{order['id']}")) == "ORDER_NOT_FOUND"
    assert error_code(stranger.post(f"/orders/{order['id']}/cancel")) == "ORDER_NOT_FOUND"


@pytest.mark.skipif(engine.dialect.name == "sqlite", reason="SQLite has no row locks")
def test_double_click_places_one_order(shopper):
    confirmation_id = shopper.preview()["confirmation_id"]
    with ThreadPoolExecutor(8) as pool:
        responses = list(pool.map(lambda _: shopper.place(confirmation_id), range(8)))
    assert sorted(r.status_code for r in responses) == [200] + [409] * 7
    assert len(shopper.get("/orders").json()) == 1


def test_order_updates_are_streamed_until_the_end(shopper, new_shopper, session, monkeypatch):
    """The order moves on while we watch: each check finds it 30 seconds older."""
    order_id = shopper.place(shopper.preview()["confirmation_id"]).json()["order"]["id"]

    async def thirty_seconds_later(_):
        session.get(Order, order_id).placed_at -= timedelta(seconds=30)
        session.commit()

    monkeypatch.setattr("app.api.commerce.asyncio.sleep", thirty_seconds_later)
    events = shopper.get(f"/orders/{order_id}/events").text.split("\n\n")
    statuses = [json.loads(event.removeprefix("data: "))["status"] for event in events if event]
    assert statuses == ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]

    assert error_code(new_shopper().get(f"/orders/{order_id}/events")) == "ORDER_NOT_FOUND"
