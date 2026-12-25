"""Restaurant search and menus. Never exposes restaurant descriptions."""

import re
from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session, contains_eager

from app.db.models import Dish, Profile, Restaurant
from app.domain.enums import Diet
from app.domain.eta import distance_km, eta_minutes
from app.domain.safety import allergen_warnings, find_violation
from app.errors import AppError, ErrorCode
from app.schemas import (
    DishOut,
    MenuDishOut,
    MenuOut,
    RestaurantMatch,
    RestaurantOut,
    SearchFilters,
    SearchOut,
)

MAX_RESTAURANTS = 8
MAX_DISHES_PER_RESTAURANT = 5


# --- Shared with the cart ---------------------------------------------------


def check_can_order(profile: Profile, restaurant: Restaurant) -> None:
    if not restaurant.is_open:
        raise AppError(
            ErrorCode.RESTAURANT_CLOSED, f"{restaurant.name} is closed and can't take orders."
        )
    if restaurant.city != profile.city:
        raise AppError(
            ErrorCode.OUT_OF_DELIVERY_AREA,
            f"{restaurant.name} is in {restaurant.city}, but the user is in {profile.city}.",
        )


def check_dish_is_safe(profile: Profile, dish: Dish) -> None:
    if violation := find_violation(dish, Diet(profile.diet), profile.allergens):
        raise violation


def delivery_eta(profile: Profile, restaurant: Restaurant, prep_minutes: int) -> int:
    km = distance_km(profile.lat, profile.lng, restaurant.lat, restaurant.lng)
    return eta_minutes(prep_minutes, km)


def describe_restaurant(restaurant: Restaurant) -> RestaurantOut:
    return RestaurantOut.model_validate(restaurant, from_attributes=True)


def _dish_fields(profile: Profile, dish: Dish) -> dict:
    fields = {name: getattr(dish, name) for name in DishOut.model_fields if name != "eta_minutes"}
    return fields | {"eta_minutes": delivery_eta(profile, dish.restaurant, dish.prep_minutes)}


# --- Text matching ----------------------------------------------------------


def _words(text: str) -> set[str]:
    """Lower-case words without a plural 's', so 'Biryanis' matches 'Biryani'."""
    return {word.removesuffix("s") for word in re.findall(r"[a-z0-9]+", text.lower())}


def _match_query(dishes: list[Dish], query: str | None) -> list[Dish]:
    """Match dish names and cuisines first, then fall back to restaurant names.

    Restaurant names mislead (a "Dosa House" may sell North Indian food), so they
    only count when no dish matches.
    """
    wanted = _words(query or "")
    if not wanted:
        return dishes
    by_dish = [d for d in dishes if wanted <= _words(f"{d.name} {d.restaurant.cuisine}")]
    return by_dish or [d for d in dishes if wanted <= _words(d.restaurant.name)]


# --- Use cases --------------------------------------------------------------


def search(session: Session, profile: Profile, filters: SearchFilters) -> SearchOut:
    statement = (
        select(Dish)
        .join(Dish.restaurant)
        .options(contains_eager(Dish.restaurant))
        .where(Restaurant.city == profile.city)
        .order_by(Restaurant.rating.desc(), Restaurant.id, Dish.rating.desc(), Dish.id)
    )
    if filters.cuisine:
        statement = statement.where(Restaurant.cuisine == filters.cuisine)
    if filters.min_rating is not None:
        statement = statement.where(Restaurant.rating >= filters.min_rating)
    if filters.veg_only:
        statement = statement.where(Dish.veg_type == "veg")
    if filters.max_price is not None:
        statement = statement.where(Dish.price <= filters.max_price)
    if filters.min_spice is not None:
        statement = statement.where(Dish.spice_level >= filters.min_spice)
    if filters.max_spice is not None:
        statement = statement.where(Dish.spice_level <= filters.max_spice)

    closed: set[str] = set()
    blocked = 0
    matches: dict[str, list[DishOut]] = defaultdict(list)
    restaurants: dict[str, Restaurant] = {}

    for dish in _match_query(list(session.scalars(statement)), filters.query):
        described = DishOut(**_dish_fields(profile, dish))
        if filters.max_eta_minutes and described.eta_minutes > filters.max_eta_minutes:
            continue
        if not dish.restaurant.is_open:
            closed.add(dish.restaurant.name)
        elif find_violation(dish, Diet(profile.diet), profile.allergens):
            blocked += 1
        else:
            restaurants[dish.restaurant_id] = dish.restaurant
            matches[dish.restaurant_id].append(described)

    return SearchOut(
        total_restaurants=len(matches),
        restaurants=[
            RestaurantMatch(
                restaurant=describe_restaurant(restaurants[restaurant_id]),
                matching_dishes=len(dishes),
                top_dishes=dishes[:MAX_DISHES_PER_RESTAURANT],
            )
            for restaurant_id, dishes in list(matches.items())[:MAX_RESTAURANTS]
        ],
        closed_restaurants=sorted(closed),
        blocked_dishes=blocked,
        warnings=allergen_warnings(profile.allergens),
    )


def get_menu(session: Session, profile: Profile, restaurant_id: str) -> MenuOut:
    restaurant = session.get(Restaurant, restaurant_id.strip().upper())
    if restaurant is None:
        raise AppError(ErrorCode.RESTAURANT_NOT_FOUND, f"No restaurant with id {restaurant_id}.")

    dishes = []
    for dish in restaurant.dishes:
        violation = find_violation(dish, Diet(profile.diet), profile.allergens)
        dishes.append(
            MenuDishOut(
                **_dish_fields(profile, dish),
                allowed=violation is None,
                blocked_reason=violation.message if violation else None,
            )
        )
    return MenuOut(
        restaurant=describe_restaurant(restaurant),
        can_order=restaurant.is_open and restaurant.city == profile.city,
        dishes=dishes,
        warnings=allergen_warnings(profile.allergens),
    )
