"""Phase 4 Backend Tests — Hydrology, Soil Moisture, Agriculture & FAO-56 Irrigation."""
from __future__ import annotations

import asyncio
from datetime import date, datetime, timezone

import pytest
from pydantic import ValidationError

from backend.agriculture_service import (
    compute_effective_rainfall_usda_scs,
    compute_et0_hargreaves,
    compute_et0_penman_monteith,
    compute_irrigation_water_balance,
    determine_crop_stage,
)
from backend.contracts import TemporalClass
from backend.hydrology_service import HYDROLOGICAL_STATIONS
from backend.monsoon_contracts import ScientificClassification
from backend.phase4_contracts import FarmProfileCreate, ReservoirRecord, SoilProductType
from backend.phase4_routes import register_phase4_routes
from backend.providers.cwc_nwdp_adapter import CWCNWDPAdapter
from backend.providers.era5_land_adapter import ERA5LandSoilAdapter
from backend.providers.imd_agromet_adapter import IMDAgrometAdapter
from backend.providers.smap_adapter import NASASMAPAdapter, decode_smap_surface_flags, is_smap_retrieval_acceptable
from backend.soil_moisture_service import compute_available_water_fraction, compute_soil_moisture_anomaly


def test_cwc_nwdp_separates_stage_discharge_and_reservoir_storage():
    adapter = CWCNWDPAdapter()
    stations = {s.station_id: s for s in HYDROLOGICAL_STATIONS}
    now_iso = "2026-11-29T03:00:00Z"

    levels = adapter.parse_river_level_records(
        [{"station_id": "CWC-DEL-01", "observed_at_utc": now_iso, "water_level_m": 205.50, "rate_of_change_m_per_hr": 0.12}],
        stations,
    )
    assert len(levels) == 1
    assert levels[0].water_level_m == 205.50
    assert levels[0].above_danger_level is True
    assert levels[0].datum_name == "GTS / Mean Sea Level (MSL)"

    discharges = adapter.parse_discharge_records(
        [{"station_id": "CWC-PAT-01", "observed_at_utc": now_iso, "discharge_m3_s": 12450.0, "measurement_method": "ADCP"}],
        stations,
    )
    assert len(discharges) == 1
    assert discharges[0].unit == "m3/s"
    assert discharges[0].discharge_m3_s == 12450.0

    reservoirs = adapter.parse_reservoir_records(
        [
            {
                "reservoir_id": "CWC-RES-BHAKRA",
                "reservoir_name": "Bhakra",
                "river_basin": "Indus",
                "state": "HP",
                "lat": 31.41,
                "lon": 76.43,
                "observed_at_utc": now_iso,
                "water_level_m": 510.2,
                "live_storage_bcm": 4.5,
                "full_capacity_bcm": 6.0,
            }
        ]
    )
    assert reservoirs[0].pct_of_capacity == 75.0
    assert reservoirs[0].collection_method == "manual_daily"

    # Cannot set pct_of_capacity if full_capacity_bcm is unknown
    with pytest.raises(ValidationError):
        ReservoirRecord(
            reservoir_id="R1",
            reservoir_name="Test",
            river_basin="Ganga",
            state="UP",
            lat=25.0,
            lon=80.0,
            observed_at_utc=datetime.now(timezone.utc),
            live_storage_bcm=2.0,
            full_capacity_bcm=None,
            pct_of_capacity=50.0,
            classification=ScientificClassification.OBSERVED,
            provider_id="cwc-nwdp",
            provenance=reservoirs[0].provenance,
        )


def test_era5_land_reanalysis_and_smap_surface_quality_flags():
    era5 = ERA5LandSoilAdapter()
    samples = era5.parse_soil_water_samples(
        [
            {"variable": "swvl1", "valid_time_utc": "2026-11-24T00:00:00Z", "lat": 19.08, "lon": 72.88, "value": 0.28},
            {"variable": "swvl3", "valid_time_utc": "2026-11-24T00:00:00Z", "lat": 19.08, "lon": 72.88, "value": 0.34},
        ]
    )
    assert samples[0].product_type == SoilProductType.REANALYSIS_SOIL_WATER_ESTIMATE
    assert samples[0].temporal_class == TemporalClass.REANALYSIS
    assert samples[0].depth_interval_cm == "0-7 cm"
    assert samples[0].is_root_zone is False
    assert samples[1].depth_interval_cm == "28-100 cm"
    assert samples[1].is_root_zone is True

    # SMAP: surface-only (~0-5 cm), retrieval_qual_flag in {0, 8}, surface_flag bitmasking
    smap = NASASMAPAdapter()
    assert decode_smap_surface_flags(1 << 3) == ["urban_area"]
    assert is_smap_retrieval_acceptable(0, []) is True
    assert is_smap_retrieval_acceptable(8, ["dense_vegetation_vwc_gt_3kg_m2"]) is True
    assert is_smap_retrieval_acceptable(1, []) is False
    assert is_smap_retrieval_acceptable(0, ["urban_area"]) is False

    smap_recs = smap.parse_smap_retrievals(
        [
            {"valid_time_utc": "2026-11-28T06:00:00Z", "lat": 19.08, "lon": 72.88, "soil_moisture": 0.22, "retrieval_qual_flag": 0, "surface_flag": 0},
            {"valid_time_utc": "2026-11-28T06:00:00Z", "lat": 19.08, "lon": 72.88, "soil_moisture": 0.18, "retrieval_qual_flag": 0, "surface_flag": 1 << 3},
        ]
    )
    assert smap_recs[0].product_type == SoilProductType.SATELLITE_SURFACE_RETRIEVAL
    assert smap_recs[0].is_root_zone is False
    assert smap_recs[0].quality_acceptable is True
    assert smap_recs[1].quality_acceptable is False

    # Soil available water fraction & anomaly gate
    awf = compute_available_water_fraction(0.25, 0.35, 0.15)
    assert awf["available_water_fraction"] == 0.5
    anom_gate = compute_soil_moisture_anomaly(0.25, [0.22] * 5)
    assert anom_gate["status"] == "INSUFFICIENT_DATA"


def test_agromet_crop_stage_fao56_et0_and_farm_consent():
    agromet = IMDAgrometAdapter()
    advs = agromet.parse_advisories(
        [
            {
                "advisory_id": "IMD-AAS-01",
                "issued_at_utc": "2026-11-28T06:00:00Z",
                "valid_from_utc": "2026-11-28T06:00:00Z",
                "valid_to_utc": "2026-12-02T06:00:00Z",
                "state": "Maharashtra",
                "district": "Pune",
                "crop": "Wheat",
                "language": "mr",
                "original_text": "Preserve verbatim Marathi/English advisory text.",
            }
        ]
    )
    assert advs[0].is_official_imd is True
    assert advs[0].language == "mr"

    # Unknown crop stage when sowing_date missing
    unknown = determine_crop_stage("wheat_rabi", None)
    assert unknown["status"] == "CROP_STAGE_UNKNOWN"

    known = determine_crop_stage("wheat_rabi", "2026-10-15", reference_date=date(2026, 11, 29))
    assert known["status"] == "ESTIMATED_FROM_SOWING_DATE"
    assert known["days_after_sowing"] == 45
    assert known["kc"] == 0.85

    # FAO-56 Penman-Monteith & Hargreaves ET0
    et0_pm = compute_et0_penman_monteith(
        tmean_c=25.0, tmax_c=31.0, tmin_c=19.0, rh_mean_pct=55.0, u2_ms=2.0, rn_mj_m2_day=14.0
    )
    assert 3.0 < et0_pm < 7.0
    et0_hg = compute_et0_hargreaves(tmean_c=25.0, tmax_c=31.0, tmin_c=19.0, ra_mj_m2_day=24.0)
    assert 3.0 < et0_hg < 7.0
    assert compute_effective_rainfall_usda_scs(50.0) == 46.0

    # Irrigation refuses exact volume prescription without soil hydraulics
    wb = compute_irrigation_water_balance(et0_mm_day=4.5, kc=0.85, forecast_rain_mm=10.0, horizon_days=5)
    assert wb["status"] == "INFORMATIONAL_ESTIMATE_ONLY"
    assert wb["exact_irrigation_prescription_mm"] is None

    # Farm profile requires explicit consent
    with pytest.raises(ValidationError):
        FarmProfileCreate(
            farm_alias="North Plot",
            state="Maharashtra",
            district="Pune",
            crop_id="wheat_rabi",
            consent_given=False,
        )


def test_phase4_api_routes_and_auth_guard():
    from fastapi import FastAPI

    app = FastAPI()
    register_phase4_routes(app)

    async def _call(path: str, method: str = "GET") -> tuple[int, str]:
        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": method,
            "scheme": "http",
            "path": path.split("?")[0],
            "raw_path": path.split("?")[0].encode(),
            "query_string": (path.split("?")[1] if "?" in path else "").encode(),
            "headers": [],
            "client": ("127.0.0.1", 12345),
            "server": ("127.0.0.1", 8000),
        }
        status_code = 500
        chunks: list[bytes] = []

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(msg):
            nonlocal status_code
            if msg["type"] == "http.response.start":
                status_code = msg["status"]
            elif msg["type"] == "http.response.body":
                chunks.append(msg.get("body", b""))

        await app(scope, receive, send)
        return status_code, b"".join(chunks).decode("utf-8")

    for ep in [
        "/api/hydrology/overview",
        "/api/soil-moisture/overview?location_key=mumbai",
        "/api/agriculture/overview?location_key=mumbai&crop_id=wheat_rabi",
    ]:
        code, body = asyncio.run(_call(ep))
        assert code == 200, f"{ep} returned {code}: {body}"

    # Private farm profiles must reject unauthenticated requests (401)
    code_unauth, _ = asyncio.run(_call("/api/agriculture/farm-profiles"))
    assert code_unauth == 401
