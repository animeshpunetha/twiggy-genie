"""Diet and allergen rules. Pure functions: no database, no HTTP, no LLM."""

import re
from collections.abc import Iterable
from typing import Protocol

from app.domain.enums import Diet
from app.errors import AppError, ErrorCode

# The only allergens the menu data tracks.
TRACKED_ALLERGENS = frozenset({"dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish"})

# What people type -> what the data calls it. "nuts" is unclear, so it covers both kinds.
ALLERGEN_ALIASES: dict[str, set[str]] = {
    "milk": {"dairy"},
    "lactose": {"dairy"},
    "cheese": {"dairy"},
    "paneer": {"dairy"},
    "wheat": {"gluten"},
    "soya": {"soy"},
    "groundnut": {"peanut"},
    "nut": {"peanut", "tree_nut"},
    "cashew": {"tree_nut"},
    "almond": {"tree_nut"},
    "walnut": {"tree_nut"},
    "pistachio": {"tree_nut"},
    "prawn": {"shellfish"},
    "shrimp": {"shellfish"},
    "crab": {"shellfish"},
    "seafood": {"shellfish", "fish"},
}


class DishFacts(Protocol):
    """The dish fields these rules need. The database model already has them."""

    name: str
    veg_type: str
    jain_friendly: bool
    allergens: list[str]


def normalize_allergens(raw: Iterable[str]) -> list[str]:
    """Map user wording to tracked names. Unknown words are kept, never dropped."""
    result: set[str] = set()
    for text in raw:
        word = re.sub(r"[\s-]+", "_", text.strip().lower())
        if not word:
            continue
        singular = word.removesuffix("s")
        if singular in TRACKED_ALLERGENS:
            result.add(singular)
        else:
            result |= ALLERGEN_ALIASES.get(singular, {singular})
    return sorted(result)


def untracked_allergens(allergens: Iterable[str]) -> list[str]:
    return sorted(set(allergens) - TRACKED_ALLERGENS)


def allergen_warnings(allergens: Iterable[str]) -> list[str]:
    return [
        f"Menu data does not track '{allergen}', so we cannot confirm dishes are free of it."
        for allergen in untracked_allergens(allergens)
    ]


def fits_diet(dish: DishFacts, diet: Diet) -> bool:
    match diet:
        case Diet.NONVEG:
            return True
        case Diet.EGGETARIAN:
            return dish.veg_type in ("veg", "egg")
        case Diet.VEG:
            return dish.veg_type == "veg"
        case Diet.JAIN:
            return dish.veg_type == "veg" and dish.jain_friendly


def find_allergens(dish: DishFacts, allergens: Iterable[str]) -> list[str]:
    """Tracked allergens match the dish's tags. Others can only match its name."""
    name = dish.name.lower()
    return sorted(
        allergen
        for allergen in allergens
        if allergen in dish.allergens
        or (allergen not in TRACKED_ALLERGENS and allergen.replace("_", " ") in name)
    )


def find_violation(dish: DishFacts, diet: Diet, allergens: Iterable[str]) -> AppError | None:
    """Return why this user must not get this dish, or None if it is safe."""
    if found := find_allergens(dish, allergens):
        return AppError(
            ErrorCode.ALLERGEN_BLOCKED,
            f"{dish.name} contains {', '.join(found)}, which is on the user's allergen list.",
        )
    if not fits_diet(dish, diet):
        return AppError(ErrorCode.DIET_BLOCKED, f"{dish.name} does not fit the user's {diet} diet.")
    return None
