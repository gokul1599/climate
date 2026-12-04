"""Stage 1.1 Closeout Tests: AWC METAR Adapter, Instant Synoptic Verification, Storage Integrity & Scheduler."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from backend.forecast_matcher import match_instant_synop_records
from backend.phase8_contracts import ObservationReportingInterval, Phase8TrustState
from backend.providers.awc_metar_adapter import parse_awc_metar_json
from backend.storage import LocalArtifactObjectStore
from backend.worker_scheduler import run_scheduled_cycle_tick, verify_object_store_integrity


def test_parse_awc_metar_json_normalizes_india_stations() -> None:
    payload = [
        {
            "icaoId": "VABB",
            "reportTime": "2026-11-29T00:00:00.000Z",
            "lat": 19.089,
            "lon": 72.868,
            "temp": 26.0,
            "wspd": 10.0,
            "rawOb": "METAR VABB 290000Z 02010KT 4000 HZ SCT020 26/18 Q1014",
        },
        {
            "icaoId": "ZZZZ",
            "reportTime": "2026-11-29T00:00:00.000Z",
            "temp": 15.0,
        },
    ]
    rows = parse_awc_metar_json(payload)
    assert len(rows) == 2
    t_row = next(r for r in rows if r["variable"] == "t2m")
    w_row = next(r for r in rows if r["variable"] == "wind_speed")
    assert t_row["location_key"] == "mumbai"
    assert t_row["station_id"] == "VABB"
    assert t_row["value"] == 26.0
    assert t_row["unit"] == "degC"
    assert t_row["reporting_interval"] == ObservationReportingInterval.UTC_INSTANT_SYNOP.value
    assert t_row["temporal_class"] == "observation"
    assert w_row["unit"] == "m/s"
    assert w_row["value"] == pytest.approx(5.14, abs=0.02)


def test_match_instant_synop_records_enforces_independence_and_reaches_provisional() -> None:
    fcst_rows = []
    obs_rows = []
    cities = ["mumbai", "delhi", "chennai", "kolkata", "bengaluru", "hyderabad"]
    hours = ["2026-11-28T00:00:00+00:00", "2026-11-28T06:00:00+00:00", "2026-11-28T12:00:00+00:00", "2026-11-28T18:00:00+00:00"]
    for idx, city in enumerate(cities):
        for h_idx, h_iso in enumerate(hours):
            fcst_rows.append(
                {
                    "provider_id": "noaa-gfs",
                    "model_id": "noaa-gfs-0p25",
                    "cycle_label": "00z",
                    "lead_hours": h_idx * 6,
                    "valid_time_utc": h_iso,
                    "location_key": city,
                    "station_id": f"ST_{city}",
                    "grid_distance_km": 8.5,
                    "variable": "t2m",
                    "value": 25.0 + idx * 0.5,
                    "unit": "degC",
                }
            )
            # Duplicate cycle at same valid_time_utc must be excluded
            fcst_rows.append(
                {
                    "provider_id": "noaa-gfs",
                    "model_id": "noaa-gfs-0p25",
                    "cycle_label": "00z",
                    "lead_hours": h_idx * 6,
                    "valid_time_utc": h_iso,
                    "location_key": city,
                    "station_id": f"ST_{city}",
                    "grid_distance_km": 8.5,
                    "variable": "t2m",
                    "value": 99.0,
                    "unit": "degC",
                }
            )
            # Non-primary 06z cycle must be excluded
            fcst_rows.append(
                {
                    "provider_id": "noaa-gfs",
                    "model_id": "noaa-gfs-0p25",
                    "cycle_label": "06z",
                    "lead_hours": 0,
                    "valid_time_utc": h_iso,
                    "location_key": city,
                    "station_id": f"ST_{city}",
                    "grid_distance_km": 8.5,
                    "variable": "t2m",
                    "value": 26.0,
                    "unit": "degC",
                }
            )
            obs_rows.append(
                {
                    "location_key": city,
                    "station_id": f"ICAO_{city}",
                    "observed_at_utc": h_iso,
                    "variable": "t2m",
                    "value": 24.5 + idx * 0.5,
                    "unit": "degC",
                    "quality_flag": "valid",
                    "temporal_class": "observation",
                    "reporting_interval": ObservationReportingInterval.UTC_INSTANT_SYNOP.value,
                    "maturity_status": "PROVISIONAL",
                }
            )

    res = match_instant_synop_records(
        fcst_rows,
        obs_rows,
        model_id="noaa-gfs-0p25",
        variable="t2m",
        lead_hours=None,
        primary_cycle="00z",
    )
    assert res["matched_samples"] == 24
    assert res["trust_state"] == Phase8TrustState.PROVISIONAL_VERIFICATION.value
    assert res["rejected_breakdown"]["DUPLICATE_CYCLE_SAMPLE_EXCLUDED"] == 24
    assert res["rejected_breakdown"]["NON_PRIMARY_CYCLE_EXCLUDED"] == 24
    assert res["metrics"]["mae"] == pytest.approx(0.5, abs=1e-4)


def test_match_instant_synop_rejects_unverified_ghcn_interval() -> None:
    fcst = [
        {
            "provider_id": "noaa-gfs",
            "model_id": "noaa-gfs-0p25",
            "cycle_label": "00z",
            "lead_hours": 0,
            "valid_time_utc": "2026-11-28T00:00:00+00:00",
            "location_key": "bengaluru",
            "station_id": "IN001",
            "grid_distance_km": 10.0,
            "variable": "t2m",
            "value": 22.0,
            "unit": "degC",
        }
    ]
    obs = [
        {
            "location_key": "bengaluru",
            "station_id": "IN001",
            "observed_at_utc": "2026-11-28T00:00:00+00:00",
            "variable": "t2m",
            "value": 21.0,
            "unit": "degC",
            "reporting_interval": ObservationReportingInterval.SOURCE_INTERVAL_UNVERIFIED.value,
            "temporal_class": "OBSERVATION",
        }
    ]
    res = match_instant_synop_records(fcst, obs, model_id="noaa-gfs-0p25", variable="t2m", primary_cycle="00z")
    assert res["matched_samples"] == 0
    assert res["rejected_breakdown"]["INCOMPATIBLE_INSTANT_REPORTING_INTERVAL"] == 1


def test_verify_object_store_integrity_detects_valid_and_corrupted(tmp_path, monkeypatch) -> None:
    store = LocalArtifactObjectStore(tmp_path)
    ref = store.put_bytes("grib/test.grib2", b"GRIB_TEST_PAYLOAD_1234", content_type="application/octet-stream")
    monkeypatch.setattr("backend.worker_scheduler.get_runtime_object_store", lambda: store)

    ok = verify_object_store_integrity(sample_limit=10)
    assert ok["status"] == "VERIFIED"
    assert ok["verified_count"] == 1
    assert ok["total_bytes_verified"] == len(b"GRIB_TEST_PAYLOAD_1234")

    # Empty/truncated file on disk must be flagged as CORRUPT
    (tmp_path / "grib/test.grib2").write_bytes(b"")
    bad = verify_object_store_integrity(sample_limit=10)
    assert bad["status"] == "CORRUPT"
    assert "grib/test.grib2" in bad["corrupted_keys"]
    assert ref.sha256 != ""


def test_scheduler_skips_when_lock_held(monkeypatch) -> None:
    monkeypatch.setattr("backend.worker_scheduler.acquire_worker_lock", lambda *a, **kw: False)
    res = run_scheduled_cycle_tick(worker_id="worker-2")
    assert res["skipped"] is True
    assert res["reason"] == "LOCK_HELD_BY_ANOTHER_WORKER"
