import pytest
from sqlalchemy import select

from app.db.models import Dish, Restaurant
from tests.conftest import error_code


def dish_where(session, *conditions, city="Bengaluru", is_open=True) -> Dish:
    return session.scalars(
        select(Dish)
        .join(Dish.restaurant)
        .where(Restaurant.city == city, Restaurant.is_open == is_open, *conditions)
        .order_by(Dish.id)
        .limit(1)
    ).one()


def test_add_then_make_it_two_then_remove(new_shopper):
    shopper = new_shopper()
    assert shopper.add("D0001").json()["total"] == 343
    assert shopper.add("D0001", 2, mode="set").json()["total"] == 686
    assert shopper.add("D0001", 1).json()["items"][0]["quantity"] == 3
    empty = shopper.add("D0001", 0, mode="set").json()
    assert (empty["items"], empty["restaurant"]) == ([], None)


@pytest.mark.parametrize(
    ("allergen", "dish_name", "city"),
    [
        ("peanut", "Vada Pav", "Bengaluru"),
        ("dairy", "Dal Makhani", "Bengaluru"),
        ("gluten", "Pani Puri", "Bengaluru"),
        ("soy", "Chilli Paneer", "Bengaluru"),
        ("tree_nut", "Quinoa Salad", "Mumbai"),
        ("egg", "Egg Fried Rice", "Bengaluru"),
        ("shellfish", "Prawn Curry", "Chennai"),
    ],
)
def test_allergen_traps(new_shopper, session, allergen, dish_name, city):
    shopper = new_shopper("nonveg", [allergen], city)
    trap = dish_where(session, Dish.name.startswith(dish_name), city=city)
    assert error_code(shopper.add(trap.id)) == "ALLERGEN_BLOCKED"
    assert shopper.get("/cart").json()["items"] == []


@pytest.mark.parametrize(
    ("diet", "dish_name"),
    [
        ("veg", "Egg Fried Rice"),
        ("veg", "Butter Chicken"),
        ("eggetarian", "Butter Chicken"),
        ("jain", "Masala Dosa"),
    ],
)
def test_diet_traps(new_shopper, session, diet, dish_name):
    trap = dish_where(session, Dish.name.startswith(dish_name))
    assert error_code(new_shopper(diet).add(trap.id)) == "DIET_BLOCKED"


def test_closed_restaurant(new_shopper, session):
    dish = dish_where(session, is_open=False)
    assert error_code(new_shopper().add(dish.id)) == "RESTAURANT_CLOSED"


def test_other_city(new_shopper):
    assert error_code(new_shopper(city="Pune").add("D0001")) == "OUT_OF_DELIVERY_AREA"


def test_one_restaurant_per_cart_unless_replaced(new_shopper, session):
    shopper = new_shopper()
    other = dish_where(session, Dish.restaurant_id != "R001")
    shopper.add("D0001")
    assert error_code(shopper.add(other.id)) == "DIFFERENT_RESTAURANT"
    replaced = shopper.add(other.id, replace_cart=True).json()
    assert [item["dish_id"] for item in replaced["items"]] == [other.id]


def test_blocked_replacement_keeps_the_old_cart(new_shopper, session):
    shopper = new_shopper("veg")
    shopper.add("D0001")
    trap = dish_where(session, Dish.veg_type == "nonveg", Dish.restaurant_id != "R001")
    assert error_code(shopper.add(trap.id, replace_cart=True)) == "DIET_BLOCKED"
    assert shopper.get("/cart").json()["items"][0]["dish_id"] == "D0001"


def test_quantity_limits(new_shopper):
    shopper = new_shopper()
    assert error_code(shopper.add("D0001", 0)) == "INVALID_QUANTITY"
    assert shopper.add("D0001", -1).status_code == 422
    shopper.add("D0001", 50)
    assert error_code(shopper.add("D0001", 1)) == "INVALID_QUANTITY"


def test_unknown_dish(new_shopper):
    assert error_code(new_shopper().add("D9999")) == "DISH_NOT_FOUND"


def test_carts_are_private(new_shopper):
    first, second = new_shopper(), new_shopper()
    first.add("D0001")
    assert second.get("/cart").json()["items"] == []
