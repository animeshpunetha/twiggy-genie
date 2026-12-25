"""Delivery ETA = prep time + travel time based on distance."""

import math

from app.domain.enums import City

EARTH_RADIUS_KM = 6371
ROAD_FACTOR = 1.3  # roads are longer than a straight line
RIDER_SPEED_KMPH = 25

# Used when we only know the user's city, not their exact location.
CITY_CENTRES: dict[City, tuple[float, float]] = {
    City.BENGALURU: (12.9716, 77.5946),
    City.MUMBAI: (19.0760, 72.8777),
    City.DELHI: (28.6139, 77.2090),
    City.HYDERABAD: (17.3850, 78.4867),
    City.CHENNAI: (13.0827, 80.2707),
    City.PUNE: (18.5204, 73.8567),
}


def distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Straight-line distance between two points on Earth (haversine formula)."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    half_dphi = (phi2 - phi1) / 2
    half_dlng = math.radians(lng2 - lng1) / 2
    h = math.sin(half_dphi) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(half_dlng) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(h))


def travel_minutes(km: float) -> float:
    return km * ROAD_FACTOR / RIDER_SPEED_KMPH * 60


def eta_minutes(prep_minutes: int, km: float) -> int:
    """Rounded up, so we never promise faster than we calculated."""
    return math.ceil(prep_minutes + travel_minutes(km))
