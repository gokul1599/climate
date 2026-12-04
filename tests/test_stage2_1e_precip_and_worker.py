"""Stage 2.1E: WMO SYNOP 24h Precipitation, Exact 03Z-03Z Matching & Worker Reliability Tests."""
from __future__ import annotations

from backend.forecast_matcher import match_24h_precipitation_records
from backend.providers.wmo_synop_precip_adapter import decode_wmo_rrr_mm, parse_wmo_synop_24h_precip
from backend.worker_scheduler import get_six_population_verification_readiness


def test_wmo_synop_code_table_3590_and_03z_parsing() -> None:
    assert decode_wmo_rrr_mm("000") == (0.0, "VALID_ZERO_PRECIPITATION")
    assert decode_wmo_rrr_mm("990") == (0.0, "TRACE_PRECIPITATION")
    assert decode_wmo_rrr_mm("991") == (0.1, "SYNOPTIC_24H_PERIOD_VERIFIED")
    assert decode_wmo_rrr_mm("999") == (0.9, "SYNOPTIC_24H_PERIOD_VERIFIED")
    assert decode_wmo_rrr_mm("025") == (25.0, "SYNOPTIC_24H_PERIOD_VERIFIED")

    sample_raw = "\n".join([
        # 03:00 UTC i_R=2 Section 3 6991/ -> 0.1 mm, 24h interval
        "43279,2026,12,02,03,00,AAXX 02034 43279 21597 50000 10270 20247 30154 40172 70252 85800 333 10302 20260 58002 6991/ 85620 555 00001 10555=",
        # 03:00 UTC i_R=3 (omitted, no rain) -> 0.0 mm
        "43003,2026,12,02,03,00,AAXX 02034 43003 31995 30000 10232 20181 40167 70400 80001 333 20178 58003=",
        # 06:00 UTC must be excluded from 24h 03Z-03Z dataset
        "43003,2026,12,02,06,00,AAXX 02064 43003 31995 30000 10326 20165 40162 70400=",
    ])
    rows = parse_wmo_synop_24h_precip(sample_raw)
    assert len(rows) == 2
    assert rows[0]["station_id"] == "43279"
    assert rows[0]["value"] == 0.1
    assert rows[0]["reporting_interval"] == "SYNOPTIC_24H_PERIOD_VERIFIED"
    assert rows[0]["provenance"]["interval_start_utc"] == "2026-12-01T03:00:00+00:00"
    assert rows[0]["provenance"]["interval_end_utc"] == "2026-12-02T03:00:00+00:00"
    assert rows[1]["station_id"] == "43003"
    assert rows[1]["value"] == 0.0


def test_24h_precipitation_matching_exact_03z_window_and_rejections() -> None:
    # ECMWF IFS 00z cumulative tp: f027 (12.4 mm) - f003 (2.4 mm) = 10.0 mm over [03Z..03Z]
    fcst = [
        {
            "model_id": "ecmwf-ifs-0p25", "init_time_utc": "2026-12-01T00:00:00+00:00",
            "lead_hours": 3, "valid_time_utc": "2026-12-01T03:00:00+00:00",
            "valid_interval_start_utc": "2026-12-01T00:00:00+00:00",
            "valid_interval_end_utc": "2026-12-01T03:00:00+00:00",
            "temporal_aggregation": "accumulation",
            "location_key": "chennai", "station_id": "IN020040900", "grid_distance_km": 12.0,
            "variable": "tp", "value": 2.4, "unit": "mm",
        },
        {
            "model_id": "ecmwf-ifs-0p25", "init_time_utc": "2026-12-01T00:00:00+00:00",
            "lead_hours": 27, "valid_time_utc": "2026-12-02T03:00:00+00:00",
            "valid_interval_start_utc": "2026-12-01T00:00:00+00:00",
            "valid_interval_end_utc": "2026-12-02T03:00:00+00:00",
            "temporal_aggregation": "accumulation",
            "location_key": "chennai", "station_id": "IN020040900", "grid_distance_km": 12.0,
            "variable": "tp", "value": 12.4, "unit": "mm",
        },
        # Missing f003/f027 (only f024) -> must be rejected as ACCUMULATION_WINDOW_INCOMPLETE
        {
            "model_id": "ecmwf-ifs-0p25", "init_time_utc": "2026-11-30T00:00:00+00:00",
            "lead_hours": 24, "valid_time_utc": "2026-12-01T00:00:00+00:00",
            "valid_interval_start_utc": "2026-11-30T00:00:00+00:00",
            "valid_interval_end_utc": "2026-12-01T00:00:00+00:00",
            "temporal_aggregation": "accumulation",
            "location_key": "chennai", "station_id": "IN020040900", "grid_distance_km": 12.0,
            "variable": "tp", "value": 5.0, "unit": "mm",
        },
    ]
    obs = [
        {
            "provider_id": "wmo-synop-ogimet", "station_id": "43279", "location_key": "chennai",
            "observed_at_utc": "2026-12-02T03:00:00+00:00", "variable": "tp",
            "value": 8.0, "unit": "mm", "quality_flag": "valid",
            "reporting_interval": "SYNOPTIC_24H_PERIOD_VERIFIED",
        },
        # Unverified GHCN row must be rejected as SOURCE_INTERVAL_UNVERIFIED
        {
            "provider_id": "noaa-ncei", "station_id": "IN020040900", "location_key": "chennai",
            "observed_at_utc": "2026-12-01T03:00:00+00:00", "variable": "tp",
            "value": 0.0, "unit": "mm", "quality_flag": "valid",
            "reporting_interval": "SOURCE_INTERVAL_UNVERIFIED",
        },
    ]
    res = match_24h_precipitation_records(fcst, obs, model_id="ecmwf-ifs-0p25")
    assert res["matched_samples"] == 1
    assert res["matched_pairs"][0]["forecast_value"] == 10.0
    assert res["matched_pairs"][0]["observed_value"] == 8.0
    assert res["mae"] == 2.0
    assert res["rejected_breakdown"]["ACCUMULATION_WINDOW_INCOMPLETE"] == 1
    assert res["rejected_breakdown"]["SOURCE_INTERVAL_UNVERIFIED"] == 1
    assert res["status"] == "INSUFFICIENT_SAMPLES"


def test_six_population_readiness_structure() -> None:
    res = get_six_population_verification_readiness()
    assert len(res["populations"]) == 6
    names = {p["population"] for p in res["populations"]}
    assert names == {
        "GFS temperature",
        "ECMWF IFS temperature",
        "ECMWF ENS temperature",
        "GFS precipitation",
        "ECMWF IFS precipitation",
        "ECMWF ENS precipitation",
    }
