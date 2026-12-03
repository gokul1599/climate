"""Phase 4 Hydrology & Water Intelligence Service.

Maintains a verified Indian hydrological station & reservoir registry, integrates
CWC/NWDP adapter contracts, links live NWP basin rainfall context, and strictly
separates river_level_m, discharge_m3_s, reservoir_level_m, and live_storage_bcm.
Never fabricates river telemetry or official danger-level flood alerts.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from backend.monsoon_contracts import ScientificClassification
from backend.monsoon_service import get_monsoon_service
from backend.phase4_contracts import FloodClassification, HydrologicalStation
from backend.providers.cwc_nwdp_adapter import CWCNWDPAdapter

HYDROLOGICAL_STATIONS: list[HydrologicalStation] = [
    HydrologicalStation(
        station_id="CWC-DEL-01",
        station_name="Delhi Railway Bridge",
        river="Yamuna",
        tributary="Ganga",
        sub_basin="Upper Yamuna",
        major_basin="Ganga",
        state="Delhi",
        district="Central Delhi",
        lat=28.662,
        lon=77.248,
        agency="CWC",
        measurement_types=["river_level_m"],
        datum_name="GTS / Mean Sea Level (MSL)",
        gauge_zero_m_msl=200.0,
        official_danger_level_m=205.33,
        official_warning_level_m=204.50,
        historical_availability_note="Requires CWC/NWDP hourly telemetry feed.",
    ),
    HydrologicalStation(
        station_id="CWC-PAT-01",
        station_name="Patna Gandhighat",
        river="Ganga",
        sub_basin="Middle Ganga",
        major_basin="Ganga",
        state="Bihar",
        district="Patna",
        lat=25.622,
        lon=85.171,
        agency="CWC",
        measurement_types=["river_level_m", "discharge_m3_s"],
        datum_name="GTS / Mean Sea Level (MSL)",
        official_danger_level_m=48.60,
        official_warning_level_m=47.60,
        historical_availability_note="Requires CWC/NWDP hourly telemetry feed.",
    ),
    HydrologicalStation(
        station_id="CWC-GUW-01",
        station_name="Guwahati (Pandu)",
        river="Brahmaputra",
        sub_basin="Lower Brahmaputra",
        major_basin="Brahmaputra",
        state="Assam",
        district="Kamrup Metropolitan",
        lat=26.171,
        lon=91.678,
        agency="CWC",
        measurement_types=["river_level_m", "discharge_m3_s"],
        datum_name="GTS / Mean Sea Level (MSL)",
        official_danger_level_m=49.68,
        official_warning_level_m=48.68,
        historical_availability_note="Requires CWC/NWDP hourly telemetry feed.",
    ),
    HydrologicalStation(
        station_id="CWC-POL-01",
        station_name="Polavaram",
        river="Godavari",
        sub_basin="Lower Godavari",
        major_basin="Godavari",
        state="Andhra Pradesh",
        district="Eluru",
        lat=17.248,
        lon=81.646,
        agency="CWC",
        measurement_types=["river_level_m", "discharge_m3_s"],
        datum_name="GTS / Mean Sea Level (MSL)",
        official_danger_level_m=None,
        historical_availability_note="Danger level & telemetry require CWC/NWDP API credentials.",
    ),
    HydrologicalStation(
        station_id="CWC-VIJ-01",
        station_name="Vijayawada (Prakasam Barrage)",
        river="Krishna",
        sub_basin="Lower Krishna",
        major_basin="Krishna",
        state="Andhra Pradesh",
        district="NTR",
        lat=16.506,
        lon=80.605,
        agency="CWC",
        measurement_types=["river_level_m", "discharge_m3_s"],
        datum_name="GTS / Mean Sea Level (MSL)",
        official_danger_level_m=None,
        historical_availability_note="Danger level & telemetry require CWC/NWDP API credentials.",
    ),
]

RESERVOIR_CATALOG: list[dict[str, Any]] = [
    {
        "reservoir_id": "CWC-RES-BHAKRA",
        "reservoir_name": "Bhakra (Gobind Sagar)",
        "river_basin": "Indus (Sutlej)",
        "state": "Himachal Pradesh",
        "lat": 31.411,
        "lon": 76.433,
        "full_capacity_bcm": 6.229,
        "collection_method": "manual_daily",
    },
    {
        "reservoir_id": "CWC-RES-TEHRI",
        "reservoir_name": "Tehri Reservoir",
        "river_basin": "Ganga (Bhagirathi)",
        "state": "Uttarakhand",
        "lat": 30.378,
        "lon": 78.480,
        "full_capacity_bcm": 2.615,
        "collection_method": "manual_daily",
    },
    {
        "reservoir_id": "CWC-RES-HIRAKUD",
        "reservoir_name": "Hirakud Reservoir",
        "river_basin": "Mahanadi",
        "state": "Odisha",
        "lat": 21.570,
        "lon": 83.871,
        "full_capacity_bcm": 5.378,
        "collection_method": "manual_daily",
    },
    {
        "reservoir_id": "CWC-RES-NAGSAGAR",
        "reservoir_name": "Nagarjuna Sagar",
        "river_basin": "Krishna",
        "state": "Telangana / Andhra Pradesh",
        "lat": 16.576,
        "lon": 79.313,
        "full_capacity_bcm": 5.108,
        "collection_method": "manual_daily",
    },
    {
        "reservoir_id": "CWC-RES-METTUR",
        "reservoir_name": "Mettur (Stanley Reservoir)",
        "river_basin": "Cauvery",
        "state": "Tamil Nadu",
        "lat": 11.799,
        "lon": 77.800,
        "full_capacity_bcm": 2.647,
        "collection_method": "manual_daily",
    },
]


class HydrologyService:
    """Orchestrates Phase 4 Hydrology & Water Intelligence."""

    def __init__(self) -> None:
        self._cwc = CWCNWDPAdapter()

    def get_overview(self) -> dict[str, Any]:
        now_utc = datetime.now(timezone.utc)
        monsoon = get_monsoon_service().get_rainfall_distribution()
        return {
            "generated_at_utc": now_utc.isoformat(),
            "provider_status": {
                "provider_id": self._cwc.provider_id,
                "display_name": "Central Water Commission (CWC) / National Water Data Portal (NWDP)",
                "credentials_configured": self._cwc.has_credentials(),
                "access_status": "LIVE_ACCESS" if self._cwc.has_credentials() else "ACCESS_REQUIRES_CREDENTIALS",
                "docs_url": "https://nwdp.nwic.gov.in/",
                "ogd_url": "https://data.gov.in/",
                "note": (
                    "CWC/NWDP telemetry credentials (DATA_GOV_IN_API_KEY / NWDP_API_KEY) are not configured. "
                    "Station registry & basin metadata are provided; zero river levels, discharge, or reservoir storage values are fabricated."
                ),
            },
            "stations": [
                {
                    **st.model_dump(mode="json"),
                    "latest_river_level_m": None,
                    "latest_discharge_m3_s": None,
                    "telemetry_status": "NOT_CONFIGURED",
                }
                for st in HYDROLOGICAL_STATIONS
            ],
            "reservoirs": [
                {
                    **r,
                    "live_storage_bcm": None,
                    "water_level_m": None,
                    "pct_of_capacity": None,
                    "storage_status": "NOT_CONFIGURED (manual_daily feed required)",
                }
                for r in RESERVOIR_CATALOG
            ],
            "flood_intelligence": {
                "classification": FloodClassification.INSUFFICIENT_DATA.value,
                "official_flood_warnings": [],
                "basin_rainfall_context": {
                    "data_evidence_class": monsoon.get("data_evidence_class", "LIVE_POINT_FORECAST"),
                    "all_india_city_sample_mean_mm": monsoon["national"]["area_weighted_mm"],
                    "note": "Forecast city rainfall context only; river-levelreadings and flood inundation are NOT derived from rainfall alone.",
                },
                "scientific_note": (
                    "River stage (m), river discharge (m3/s), reservoir level (m), and reservoir storage (BCM) are distinct variables. "
                    "Flood probability & inundation mapping require calibrated hydrological/hydraulic models + verified CWC danger levels."
                ),
            },
        }


_hydrology_service: HydrologyService | None = None


def get_hydrology_service() -> HydrologyService:
    global _hydrology_service
    if _hydrology_service is None:
        _hydrology_service = HydrologyService()
    return _hydrology_service
