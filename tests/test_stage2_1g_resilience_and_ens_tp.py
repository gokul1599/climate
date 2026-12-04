"""Stage 2.1G tests: Worker fault isolation, unique execution IDs, India SYNOP coding, ENS 03Z-03Z tp, and metrics."""
from __future__ import annotations

import time
from datetime import datetime, timezone

import pytest

from backend import worker_scheduler
from backend.ensemble_engine import reconstruct_ens_24h_tp_members
from backend.forecast_matcher import match_24h_precipitation_records
from backend.providers.wmo_synop_precip_adapter import parse_wmo_synop_24h_precip


def test_worker_provider_timeout_isolation_and_unique_execution_id(monkeypatch):
    monkeypatch.setattr(worker_scheduler, "acquire_worker_lock", lambda *a, **k: True)
    monkeypatch.setattr(worker_scheduler, "release_worker_lock", lambda *a, **k: None)
    monkeypatch.setattr(worker_scheduler, "record_worker_heartbeat", lambda **k: None)
    monkeypatch.setattr(worker_scheduler, "archive_noaa_gfs_cycle", lambda **k: {"status": "COMPLETED", "points_persisted": 10})
    monkeypatch.setattr(worker_scheduler, "archive_ecmwf_ifs_cycle", lambda **k: {"status": "COMPLETED", "points_persisted": 10})
    monkeypatch.setattr(worker_scheduler, "ingest_awc_metar_india", lambda **k: {"status": "COMPLETED", "rows_persisted": 5})
    monkeypatch.setattr(worker_scheduler, "ingest_wmo_synop_24h_precip", lambda **k: {"status": "COMPLETED", "rows_persisted": 8})
    monkeypatch.setattr(worker_scheduler, "reconcile_observation_revisions", lambda: {"status": "COMPLETED"})
    monkeypatch.setattr(worker_scheduler, "run_live_verification_snapshot", lambda: {"status": "COMPLETED"})
    monkeypatch.setattr(worker_scheduler, "probe_provider_health_summary", lambda: {"status": "COMPLETED"})
    monkeypatch.setattr(worker_scheduler, "verify_object_store_integrity", lambda **k: {"status": "VERIFIED"})

    def _slow_ghcn(**kwargs):
        time.sleep(2.5)
        return {"status": "COMPLETED"}

    monkeypatch.setattr(worker_scheduler, "ingest_ghcn_station_observations", _slow_ghcn)
    monkeypatch.setattr(
        "backend.ensemble_engine.fetch_ecmwf_ifs_ensemble_slice",
        lambda **k: {"status": "COMPLETED", "member_count": 50},
    )
    monkeypatch.setattr("backend.ensemble_engine.verify_persisted_ensemble_cycles", lambda: {"status": "COMPLETED"})
    monkeypatch.setattr("backend.ensemble_engine.verify_ens_24h_precipitation_cycles", lambda: {"verified_pairs": 0})

    res1 = worker_scheduler.run_scheduled_cycle_tick(
        worker_id="test-worker",
        ghcn_locations=["chennai"],
        provider_deadlines={"ghcn_refresh": 0.05},
    )
    res2 = worker_scheduler.run_scheduled_cycle_tick(
        worker_id="test-worker",
        ghcn_locations=["chennai"],
        provider_deadlines={"ghcn_refresh": 0.05},
    )

    assert res1["execution_id"] != res2["execution_id"]
    assert res1["execution_status"] == "PARTIAL_SUCCESS"
    assert res1["timeout_count"] >= 1
    assert any("noaa-ncei-ghcn" in fp for fp in res1["failed_providers"])
    # Critical forecast & SYNOP jobs still completed despite GHCN timeout
    assert res1["noaa_gfs"]["status"] == "COMPLETED"
    assert res1["ecmwf_ifs"]["status"] == "COMPLETED"
    assert res1["wmo_synop_24h_precip"]["status"] == "COMPLETED"


def test_worker_interrupted_releases_lock_and_records_status(monkeypatch):
    released = []
    heartbeats = []
    monkeypatch.setattr(worker_scheduler, "acquire_worker_lock", lambda *a, **k: True)
    monkeypatch.setattr(worker_scheduler, "release_worker_lock", lambda k, o: released.append((k, o)))
    monkeypatch.setattr(worker_scheduler, "record_worker_heartbeat", lambda **k: heartbeats.append(k))
    monkeypatch.setattr(worker_scheduler, "archive_noaa_gfs_cycle", lambda **k: (_ for _ in ()).throw(KeyboardInterrupt("SIGTERM")))

    with pytest.raises(KeyboardInterrupt):
        worker_scheduler.run_scheduled_cycle_tick(worker_id="sigterm-worker")

    assert len(released) == 1
    assert heartbeats[-1]["status"] == "INTERRUPTED"


def test_india_synop_coding_03z_vs_wrong_time_and_station():
    raw = "\n".join(
        [
            # Valid India 03Z 6991/ -> 0.1 mm, INDIA_REGION_II_6RRR_SINCE_0300
            "43279,2026,12,02,03,00,AAXX 02034 43279 21597 50000 10270 333 6991/=",
            # Valid standard 7R24 -> 12.5 mm, STANDARD_7R24
            "43003,2026,12,02,03,00,AAXX 02034 43003 11995 30000 333 70125=",
            # Wrong report time (06:00 UTC) -> excluded
            "43279,2026,12,02,06,00,AAXX 02064 43279 21597 50000 333 60051=",
            # Wrong/unmapped station -> excluded
            "99999,2026,12,02,03,00,AAXX 02034 99999 21597 50000 333 6005/=",
            # Missing RRR (///) -> MISSING_PRECIPITATION
            "43128,2026,12,02,03,00,AAXX 02034 43128 21597 50000 333 6////=",
        ]
    )
    rows = parse_wmo_synop_24h_precip(raw)
    assert len(rows) == 3
    by_st = {r["station_id"]: r for r in rows}

    assert by_st["43279"]["value"] == 0.1
    assert by_st["43279"]["provenance"]["coding_convention"] == "INDIA_REGION_II_6RRR_SINCE_0300"
    assert by_st["43279"]["provenance"]["yyggiw"] == "02034"

    assert by_st["43003"]["value"] == 12.5
    assert by_st["43003"]["provenance"]["coding_convention"] == "STANDARD_7R24"

    assert by_st["43128"]["value"] is None
    assert by_st["43128"]["quality_flag"] == "missing"
    assert by_st["43128"]["provenance"]["precip_classification"] == "MISSING_PRECIPITATION"


def test_reconstruct_ens_24h_tp_members_pf_cf_duplicates_and_cycles():
    init = "2026-12-03T00:00:00+00:00"
    members = [
        # Control ('cf') must be excluded
        {"forecast_type": "cf", "member_type": "control", "member_number": 0, "init_time_utc": init, "location_key": "chennai", "variable": "tp", "value": 1.0, "accumulation_start_step": 0, "accumulation_end_step": 3},
        {"forecast_type": "cf", "member_type": "control", "member_number": 0, "init_time_utc": init, "location_key": "chennai", "variable": "tp", "value": 5.0, "accumulation_start_step": 0, "accumulation_end_step": 27},
        # Member 1: 0-27 (4.5) - 0-3 (1.5) = 3.0 mm
        {"forecast_type": "pf", "member_type": "perturbed", "member_number": 1, "init_time_utc": init, "location_key": "chennai", "variable": "tp", "value": 1.5, "accumulation_start_step": 0, "accumulation_end_step": 3},
        {"forecast_type": "pf", "member_type": "perturbed", "member_number": 1, "init_time_utc": init, "location_key": "chennai", "variable": "tp", "value": 4.5, "accumulation_start_step": 0, "accumulation_end_step": 27},
        # Duplicate Member 1 step 27 -> rejected
        {"forecast_type": "pf", "member_type": "perturbed", "member_number": 1, "init_time_utc": init, "location_key": "chennai", "variable": "tp", "value": 9.9, "accumulation_start_step": 0, "accumulation_end_step": 27},
        # Member 2: 0-27 (5.5) - 0-3 (0.5) = 5.0 mm
        {"forecast_type": "pf", "member_type": "perturbed", "member_number": 2, "init_time_utc": init, "location_key": "chennai", "variable": "tp", "value": 0.5, "accumulation_start_step": 0, "accumulation_end_step": 3},
        {"forecast_type": "pf", "member_type": "perturbed", "member_number": 2, "init_time_utc": init, "location_key": "chennai", "variable": "tp", "value": 5.5, "accumulation_start_step": 0, "accumulation_end_step": 27},
        # Member 3 missing f027 -> rejected
        {"forecast_type": "pf", "member_type": "perturbed", "member_number": 3, "init_time_utc": init, "location_key": "chennai", "variable": "tp", "value": 1.0, "accumulation_start_step": 0, "accumulation_end_step": 3},
    ]
    obs = [
        {
            "provider_id": "wmo-synop-ogimet",
            "station_id": "43279",
            "location_key": "chennai",
            "observed_at_utc": "2026-12-04T03:00:00+00:00",
            "variable": "tp",
            "value": 1.0,
            "unit": "mm",
            "quality_flag": "valid",
            "reporting_interval": "SYNOPTIC_24H_PERIOD_VERIFIED",
            "provenance": {"precip_classification": "SYNOPTIC_24H_PERIOD_VERIFIED"},
        }
    ]
    res = reconstruct_ens_24h_tp_members(members, obs)
    assert res["verified_pairs"] == 1
    assert res["unique_init_cycles"] == 1  # Never counts members as independent cycles!
    assert res["sufficiency_state"] == "INSUFFICIENT_SAMPLES"
    assert res["calibration_status"] == "DEFERRED"
    assert res["matched_pairs"][0]["ensemble_mean_mm"] == 4.0  # mean(3.0, 5.0)
    assert res["matched_pairs"][0]["error_mm"] == 3.0  # 4.0 - 1.0
    assert res["rejected_breakdown"]["NON_PERTURBED_EXCLUDED"] == 2
    assert res["rejected_breakdown"]["DUPLICATE_MEMBER_STEP"] == 1
    assert res["rejected_breakdown"]["MISSING_MEMBER_STEP"] == 1


def test_signed_bias_mae_rmse_with_mixed_errors():
    fc = [
        {"model_id": "noaa-gfs-0p25", "init_time_utc": "2026-12-01T00:00:00+00:00", "lead_hours": 3, "valid_interval_start_utc": "2026-12-01T00:00:00+00:00", "valid_interval_end_utc": "2026-12-01T03:00:00+00:00", "temporal_aggregation": "accumulation", "location_key": "chennai", "station_id": "43279", "grid_distance_km": 10.0, "variable": "tp", "value": 0.0, "unit": "mm"},
        {"model_id": "noaa-gfs-0p25", "init_time_utc": "2026-12-01T00:00:00+00:00", "lead_hours": 27, "valid_interval_start_utc": "2026-12-01T00:00:00+00:00", "valid_interval_end_utc": "2026-12-02T03:00:00+00:00", "temporal_aggregation": "accumulation", "location_key": "chennai", "station_id": "43279", "grid_distance_km": 10.0, "variable": "tp", "value": 5.0, "unit": "mm"},
        {"model_id": "noaa-gfs-0p25", "init_time_utc": "2026-12-01T00:00:00+00:00", "lead_hours": 3, "valid_interval_start_utc": "2026-12-01T00:00:00+00:00", "valid_interval_end_utc": "2026-12-01T03:00:00+00:00", "temporal_aggregation": "accumulation", "location_key": "hyderabad", "station_id": "43128", "grid_distance_km": 10.0, "variable": "tp", "value": 0.0, "unit": "mm"},
        {"model_id": "noaa-gfs-0p25", "init_time_utc": "2026-12-01T00:00:00+00:00", "lead_hours": 27, "valid_interval_start_utc": "2026-12-01T00:00:00+00:00", "valid_interval_end_utc": "2026-12-02T03:00:00+00:00", "temporal_aggregation": "accumulation", "location_key": "hyderabad", "station_id": "43128", "grid_distance_km": 10.0, "variable": "tp", "value": 1.0, "unit": "mm"},
    ]
    obs = [
        {"provider_id": "wmo-synop-ogimet", "station_id": "43279", "location_key": "chennai", "observed_at_utc": "2026-12-02T03:00:00+00:00", "variable": "tp", "value": 3.0, "unit": "mm", "quality_flag": "valid", "reporting_interval": "SYNOPTIC_24H_PERIOD_VERIFIED"},
        {"provider_id": "wmo-synop-ogimet", "station_id": "43128", "location_key": "hyderabad", "observed_at_utc": "2026-12-02T03:00:00+00:00", "variable": "tp", "value": 4.0, "unit": "mm", "quality_flag": "valid", "reporting_interval": "SYNOPTIC_24H_PERIOD_VERIFIED"},
    ]
    res = match_24h_precipitation_records(fc, obs, model_id="noaa-gfs-0p25")
    # Errors: (+2.0) and (-3.0) -> MAE = 2.5, Bias = -0.5, RMSE = sqrt(13/2) = 2.55
    assert res["matched_samples"] == 2
    assert res["init_cycles"] == 1
    assert res["mae"] == 2.5
    assert res["mean_bias"] == -0.5
    assert res["rmse"] == 2.55
    assert res["status"] == "INSUFFICIENT_SAMPLES"
