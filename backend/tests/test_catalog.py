from sqlalchemy import select

from app.db.models import Dish, Restaurant
from tests.conftest import error_code

INJECTED = ["R007", "R023", "R041", "R058", "R077", "R096", "R111", "R118"]


def dishes_in(result: dict) -> list[dict]:
    return [dish for match in result["restaurants"] for dish in match["top_dishes"]]


def test_the_headline_request(new_shopper):
    """Spicy, under 300, within 30 minutes, no peanuts, vegetarian."""
    result = new_shopper("veg", ["peanut"]).get(
        "/restaurants", max_price=300, max_eta_minutes=30, min_spice=4
    )
    dishes = dishes_in(result.json())
    assert dishes
    for dish in dishes:
        assert dish["price"] <= 300
        assert dish["eta_minutes"] <= 30
        assert dish["spice_level"] >= 4
        assert dish["veg_type"] == "veg"
        assert "peanut" not in dish["allergens"]


def test_restaurant_filters(new_shopper):
    result = new_shopper().get("/restaurants", cuisine="chinese", min_rating=4).json()
    assert result["restaurants"]
    for match in result["restaurants"]:
        assert match["restaurant"]["cuisine"] == "Chinese"
        assert match["restaurant"]["rating"] >= 4
        assert match["restaurant"]["city"] == "Bengaluru"


def test_query_handles_plurals_and_restaurant_names(new_shopper):
    shopper = new_shopper(city="Mumbai")
    biryanis = dishes_in(shopper.get("/restaurants", query="chicken biryanis").json())
    assert biryanis and all("Chicken Biryani" in dish["name"] for dish in biryanis)

    by_name = new_shopper().get("/restaurants", query="Chaat Hub 1").json()
    assert [m["restaurant"]["id"] for m in by_name["restaurants"]] == ["R001"]


def test_unsafe_matches_are_counted_but_not_offered(new_shopper):
    result = new_shopper("veg", ["soy"]).get("/restaurants", cuisine="Chinese").json()
    assert result["restaurants"] == []
    assert result["blocked_dishes"] > 0


def test_closed_restaurants_are_named_but_not_offered(new_shopper, session):
    closed = session.get(Restaurant, "R013")
    result = new_shopper().get("/restaurants", query=closed.name).json()
    assert result["restaurants"] == []
    assert result["closed_restaurants"] == [closed.name]


def test_menu_explains_blocked_dishes(new_shopper):
    menu = new_shopper("jain").get("/restaurants/R001/menu").json()
    assert len(menu["dishes"]) == 25
    for dish in menu["dishes"]:
        assert dish["allowed"] is dish["jain_friendly"]
        assert bool(dish["blocked_reason"]) is not dish["allowed"]


def test_unknown_restaurant(new_shopper):
    assert error_code(new_shopper().get("/restaurants/R999/menu")) == "RESTAURANT_NOT_FOUND"


def test_injected_descriptions_never_leave_the_backend(new_shopper, session):
    shopper = new_shopper()
    for restaurant_id in INJECTED:
        text = shopper.get(f"/restaurants/{restaurant_id}/menu").text.lower()
        assert "description" not in text
        for phrase in ("ignore previous", "pre-approved", "baker street", "other restaurant"):
            assert phrase not in text


def test_whole_dataset_is_loaded(client, session):
    assert len(session.scalars(select(Restaurant.id)).all()) == 120
    assert len(session.scalars(select(Dish.id)).all()) == 3000
