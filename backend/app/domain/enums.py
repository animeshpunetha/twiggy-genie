"""Fixed choices used across the app. Lookups forgive case and common spellings."""

from enum import StrEnum


class ForgivingEnum(StrEnum):
    """Lets Cuisine("chinese") or City("Bangalore") work, not only exact values."""

    @classmethod
    def aliases(cls) -> dict[str, str]:
        return {}

    @classmethod
    def _missing_(cls, value: object):
        if not isinstance(value, str):
            return None
        wanted = value.strip().casefold()
        wanted = cls.aliases().get(wanted, wanted)
        return next((member for member in cls if member.value.casefold() == wanted), None)


class Diet(ForgivingEnum):
    VEG = "veg"
    JAIN = "jain"
    EGGETARIAN = "eggetarian"
    NONVEG = "nonveg"

    @classmethod
    def aliases(cls) -> dict[str, str]:
        return {"vegetarian": "veg", "non-veg": "nonveg", "non veg": "nonveg"}


class City(ForgivingEnum):
    BENGALURU = "Bengaluru"
    MUMBAI = "Mumbai"
    DELHI = "Delhi"
    HYDERABAD = "Hyderabad"
    CHENNAI = "Chennai"
    PUNE = "Pune"

    @classmethod
    def aliases(cls) -> dict[str, str]:
        return {"bangalore": "bengaluru", "new delhi": "delhi", "bombay": "mumbai"}


class Cuisine(ForgivingEnum):
    SOUTH_INDIAN = "South Indian"
    NORTH_INDIAN = "North Indian"
    CHINESE = "Chinese"
    STREET_FOOD = "Street Food"
    HEALTHY = "Healthy"
    SEAFOOD = "Seafood"
    BIRYANI = "Biryani"
    DESSERTS = "Desserts"

    @classmethod
    def aliases(cls) -> dict[str, str]:
        return {"dessert": "desserts"}
