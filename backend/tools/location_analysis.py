from __future__ import annotations

import logging
import math
from typing import Optional

logger = logging.getLogger(__name__)

# Earth's radius in km
EARTH_RADIUS_KM = 6371.0

# Maximum feasible human travel speed (km/h) — commercial flight + transit
MAX_FEASIBLE_SPEED_KMH = 900.0


def _haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance in kilometres."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def analyse_location_feasibility(
    user_last_latitude: Optional[float],
    user_last_longitude: Optional[float],
    merchant_latitude: Optional[float],
    merchant_longitude: Optional[float],
    time_since_last_transaction_minutes: float,
) -> dict:
    """
    Determine if the cardholder could physically travel from their last
    known location to the merchant location in the given time window.
    """
    if any(
        v is None
        for v in [
            user_last_latitude,
            user_last_longitude,
            merchant_latitude,
            merchant_longitude,
        ]
    ):
        return {
            "location_data_available": False,
            "is_feasible": True,
            "feasibility_score": 0.8,
            "distance_km": None,
            "required_speed_kmh": None,
            "max_feasible_speed_kmh": MAX_FEASIBLE_SPEED_KMH,
            "anomalies": [],
        }

    distance_km = _haversine(
        user_last_latitude, user_last_longitude,
        merchant_latitude, merchant_longitude,
    )

    time_hours = time_since_last_transaction_minutes / 60.0
    if time_hours <= 0:
        time_hours = 0.001  # avoid division by zero

    required_speed = distance_km / time_hours
    is_feasible = required_speed <= MAX_FEASIBLE_SPEED_KMH
    feasibility_score = _compute_feasibility_score(required_speed, distance_km)

    anomalies: list[str] = []
    if not is_feasible:
        anomalies.append(
            f"geographic_impossibility: {distance_km:.0f}km in "
            f"{time_since_last_transaction_minutes:.0f} minutes requires "
            f"{required_speed:.0f} km/h"
        )
    elif distance_km > 1000:
        anomalies.append(f"long_distance_travel: {distance_km:.0f}km from last location")
    elif distance_km > 100:
        anomalies.append(f"significant_distance: {distance_km:.0f}km from last location")

    return {
        "location_data_available": True,
        "is_feasible": is_feasible,
        "feasibility_score": round(feasibility_score, 3),
        "distance_km": round(distance_km, 1),
        "required_speed_kmh": round(required_speed, 1),
        "max_feasible_speed_kmh": MAX_FEASIBLE_SPEED_KMH,
        "anomalies": anomalies,
    }


def _compute_feasibility_score(required_speed: float, distance_km: float) -> float:
    """
    Score between 0 (impossible) and 1 (trivially feasible).
    Drops sharply above MAX_FEASIBLE_SPEED_KMH.
    """
    if required_speed <= 50:
        return 1.0
    if required_speed <= MAX_FEASIBLE_SPEED_KMH:
        ratio = (MAX_FEASIBLE_SPEED_KMH - required_speed) / (MAX_FEASIBLE_SPEED_KMH - 50)
        return max(0.2, ratio)
    # Impossible — score decreases with how impossible it is
    over_ratio = required_speed / MAX_FEASIBLE_SPEED_KMH
    return max(0.0, 1.0 - over_ratio)
