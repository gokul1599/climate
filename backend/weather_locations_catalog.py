"""Canonical Indian operational weather location catalog & coordinate resolver."""
from __future__ import annotations

import math

from backend.weather_contracts import LocationMetadata

CORE_INDIA_LOCATIONS: tuple[LocationMetadata, ...] = (
    LocationMetadata(location_key="mumbai", canonical_name="Mumbai", state="Maharashtra", district="Mumbai", lat=19.0760, lon=72.8777),
    LocationMetadata(location_key="new_delhi", canonical_name="New Delhi", state="Delhi", district="New Delhi", lat=28.6139, lon=77.2090),
    LocationMetadata(location_key="bengaluru", canonical_name="Bengaluru", state="Karnataka", district="Bengaluru Urban", lat=12.9716, lon=77.5946),
    LocationMetadata(location_key="chennai", canonical_name="Chennai", state="Tamil Nadu", district="Chennai", lat=13.0827, lon=80.2707),
    LocationMetadata(location_key="kolkata", canonical_name="Kolkata", state="West Bengal", district="Kolkata", lat=22.5726, lon=88.3639),
    LocationMetadata(location_key="hyderabad", canonical_name="Hyderabad", state="Telangana", district="Hyderabad", lat=17.3850, lon=78.4867),
    LocationMetadata(location_key="visakhapatnam", canonical_name="Visakhapatnam", state="Andhra Pradesh", district="Visakhapatnam", lat=17.6868, lon=83.2185),
    LocationMetadata(location_key="vijayawada", canonical_name="Vijayawada", state="Andhra Pradesh", district="NTR", lat=16.5062, lon=80.6480),
    LocationMetadata(location_key="warangal", canonical_name="Warangal", state="Telangana", district="Warangal", lat=17.9689, lon=79.5941),
    LocationMetadata(location_key="amaravati", canonical_name="Amaravati", state="Andhra Pradesh", district="Guntur", lat=16.5131, lon=80.5165),
    LocationMetadata(location_key="pune", canonical_name="Pune", state="Maharashtra", district="Pune", lat=18.5204, lon=73.8567),
    LocationMetadata(location_key="ahmedabad", canonical_name="Ahmedabad", state="Gujarat", district="Ahmedabad", lat=23.0225, lon=72.5714),
    LocationMetadata(location_key="jaipur", canonical_name="Jaipur", state="Rajasthan", district="Jaipur", lat=26.9124, lon=75.7873),
    LocationMetadata(location_key="kochi", canonical_name="Kochi", state="Kerala", district="Ernakulam", lat=9.9312, lon=76.2673),
    LocationMetadata(location_key="thiruvananthapuram", canonical_name="Thiruvananthapuram", state="Kerala", district="Thiruvananthapuram", lat=8.5241, lon=76.9366),
    LocationMetadata(location_key="bhubaneswar", canonical_name="Bhubaneswar", state="Odisha", district="Khordha", lat=20.2961, lon=85.8245),
    LocationMetadata(location_key="guwahati", canonical_name="Guwahati", state="Assam", district="Kamrup Metro", lat=26.1445, lon=91.7362),
    LocationMetadata(location_key="patna", canonical_name="Patna", state="Bihar", district="Patna", lat=25.5941, lon=85.1376),
    LocationMetadata(location_key="lucknow", canonical_name="Lucknow", state="Uttar Pradesh", district="Lucknow", lat=26.8467, lon=80.9462),
    LocationMetadata(location_key="bhopal", canonical_name="Bhopal", state="Madhya Pradesh", district="Bhopal", lat=23.2599, lon=77.4126),
    LocationMetadata(location_key="nagpur", canonical_name="Nagpur", state="Maharashtra", district="Nagpur", lat=21.1458, lon=79.0882),
    LocationMetadata(location_key="chandigarh", canonical_name="Chandigarh", state="Chandigarh", district="Chandigarh", lat=30.7333, lon=76.7794),
    LocationMetadata(location_key="srinagar", canonical_name="Srinagar", state="Jammu & Kashmir", district="Srinagar", lat=34.0837, lon=74.7973),
    LocationMetadata(location_key="leh", canonical_name="Leh", state="Ladakh", district="Leh", lat=34.1526, lon=77.5771),
    LocationMetadata(location_key="panaji", canonical_name="Panaji", state="Goa", district="North Goa", lat=15.4909, lon=73.8278),
    LocationMetadata(location_key="port_blair", canonical_name="Port Blair", state="Andaman & Nicobar Islands", district="South Andaman", lat=11.6234, lon=92.7265),
)

_BY_KEY: dict[str, LocationMetadata] = {loc.location_key: loc for loc in CORE_INDIA_LOCATIONS}
_ALIASES: dict[str, str] = {
    "delhi": "new_delhi",
    "bangalore": "bengaluru",
    "vizag": "visakhapatnam",
    "madras": "chennai",
    "calcutta": "kolkata",
    "bombay": "mumbai",
    "trivandrum": "thiruvananthapuram",
    "poona": "pune",
    "bza": "vijayawada",
}


def resolve_location(
    *,
    location_key: str | None = None,
    lat: float | None = None,
    lon: float | None = None,
    name: str | None = None,
) -> LocationMetadata:
    if location_key:
        norm = location_key.strip().lower().replace("-", "_").replace(" ", "_")
        norm = _ALIASES.get(norm, norm)
        if norm in _BY_KEY:
            return _BY_KEY[norm]

    if lat is not None and lon is not None:
        # Check if within 15 km of a canonical station/city first
        best: LocationMetadata | None = None
        best_dist = float("inf")
        for loc in CORE_INDIA_LOCATIONS:
            d = math.hypot((loc.lat - lat) * 111.0, (loc.lon - lon) * 105.0)
            if d < best_dist:
                best_dist = d
                best = loc
        if best is not None and best_dist <= 15.0 and not name:
            return best
        safe_key = f"coord_{lat:.2f}_{lon:.2f}".replace("-", "m").replace(".", "p")
        return LocationMetadata(
            location_key=safe_key,
            canonical_name=name or f"{lat:.2f}°N, {lon:.2f}°E",
            state=best.state if best else "India",
            district=best.district if best else None,
            lat=lat,
            lon=lon,
        )

    return _BY_KEY["mumbai"]


def list_core_locations() -> list[LocationMetadata]:
    return list(CORE_INDIA_LOCATIONS)
