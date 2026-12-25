"""Pure rules: no database or HTTP."""

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import pytest

from app.domain.enums import City, Cuisine, Diet
from app.domain.eta import distance_km, eta_minutes
from app.domain.order_status import OrderStatus, status_at
from app.domain.safety import find_violation, normalize_allergens, untracked_allergens


@dataclass
class FakeDish:
    name: str = "Dish"
    veg_type: str = "veg"
    jain_friendly: bool = False
    allergens: list[str] = field(default_factory=list)


JAIN = FakeDish(jain_friendly=True)
VEG = FakeDish()
EGG = FakeDish(veg_type="egg")
MEAT = FakeDish(veg_type="nonveg")


@pytest.mark.parametrize(
    ("diet", "allowed"),
    [
        (Diet.JAIN, [JAIN]),
        (Diet.VEG, [JAIN, VEG]),
        (Diet.EGGETARIAN, [JAIN, VEG, EGG]),
        (Diet.NONVEG, [JAIN, VEG, EGG, MEAT]),
    ],
)
def test_each_diet_allows_only_its_dishes(diet, allowed):
    dishes = [JAIN, VEG, EGG, MEAT]
    assert [d for d in dishes if find_violation(d, diet, []) is None] == allowed


@pytest.mark.parametrize(
    ("typed", "stored"),
    [
        (["Peanuts"], ["peanut"]),
        (["tree nuts"], ["tree_nut"]),
        (["nuts"], ["peanut", "tree_nut"]),
        (["Milk", "eggs"], ["dairy", "egg"]),
        (["prawns"], ["shellfish"]),
        (["sesame", " "], ["sesame"]),
    ],
)
def test_allergen_wording_is_normalized(typed, stored):
    assert normalize_allergens(typed) == stored


def test_untracked_allergen_is_reported_and_matched_by_name():
    assert untracked_allergens(["fish", "dairy"]) == ["fish"]
    fish_fry = FakeDish(name="Fish Fry", veg_type="nonveg")
    assert find_violation(fish_fry, Diet.NONVEG, ["fish"]).code == "ALLERGEN_BLOCKED"


def test_enums_forgive_common_spellings():
    assert City("bangalore") is City.BENGALURU
    assert Cuisine("chinese") is Cuisine.CHINESE
    assert Diet("Non-Veg") is Diet.NONVEG
    with pytest.raises(ValueError):
        City("Kolkata")


def test_eta_is_prep_plus_travel():
    assert eta_minutes(prep_minutes=20, km=0) == 20
    # 10 km x 1.3 at 25 km/h = 31.2 minutes
    assert eta_minutes(prep_minutes=20, km=10) == 52


def test_distance_of_one_degree_latitude():
    assert distance_km(12, 77, 13, 77) == pytest.approx(111.2, abs=0.1)


@pytest.mark.parametrize(
    ("seconds", "status"),
    [
        (0, OrderStatus.PLACED),
        (30, OrderStatus.ACCEPTED),
        (60, OrderStatus.PREPARING),
        (90, OrderStatus.OUT_FOR_DELIVERY),
        (120, OrderStatus.DELIVERED),
        (99999, OrderStatus.DELIVERED),
    ],
)
def test_order_moves_through_every_stage(seconds, status):
    now = datetime(2026, 12, 25, tzinfo=UTC)
    assert status_at(now - timedelta(seconds=seconds), None, now) is status
