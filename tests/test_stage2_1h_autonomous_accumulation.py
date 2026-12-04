"""Stage 2.1H tests: Subprocess orphan prevention, stale lock guard, missed-cycle recovery, workflow validation, and Trust Center classification."""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

from backend import worker_scheduler


def test_subprocess_killpg_prevents_orphan_writes(tmp_path):
    marker = tmp_path / "orphan_wrote.txt"
    script = tmp_path / "slow_child.py"
    script.write_text(
        f"import time\ntime.sleep(0.5)\nopen({str(marker)!r}, 'w').write('ORPHAN_WRITE')\n",
        encoding="utf-8",
    )
    proc = subprocess.Popen(
        [sys.executable, str(script)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=(os.name == "posix"),
    )
    try:
        proc.communicate(timeout=0.1)
        assert False, "Expected TimeoutExpired"
    except subprocess.TimeoutExpired:
        worker_scheduler._terminate_process_group(proc)

    time.sleep(0.6)
    assert not marker.exists(), "Terminated child must never perform orphan post-timeout writes"


def test_stale_lock_owner_cannot_overwrite_heartbeat(monkeypatch):
    heartbeats = []
    monkeypatch.setattr(worker_scheduler, "acquire_worker_lock", lambda *a, **k: True)
    monkeypatch.setattr(worker_scheduler, "release_worker_lock", lambda *a, **k: None)
    monkeypatch.setattr(worker_scheduler, "is_lock_owned_by", lambda *a, **k: False)
    monkeypatch.setattr(worker_scheduler, "record_worker_heartbeat", lambda **k: heartbeats.append(k))
    monkeypatch.setattr(worker_scheduler, "archive_noaa_gfs_cycle", lambda **k: {"status": "COMPLETED"})
    monkeypatch.setattr(worker_scheduler, "archive_ecmwf_ifs_cycle", lambda **k: {"status": "COMPLETED"})
    monkeypatch.setattr(worker_scheduler, "ingest_ghcn_station_observations", lambda **k: {"status": "COMPLETED"})
    monkeypatch.setattr(worker_scheduler, "ingest_awc_metar_india", lambda **k: {"status": "COMPLETED"})
    monkeypatch.setattr(worker_scheduler, "ingest_wmo_synop_24h_precip", lambda **k: {"status": "COMPLETED"})
    monkeypatch.setattr(worker_scheduler, "reconcile_observation_revisions", lambda: {"status": "COMPLETED"})
    monkeypatch.setattr(worker_scheduler, "run_live_verification_snapshot", lambda: {"status": "COMPLETED"})
    monkeypatch.setattr(worker_scheduler, "probe_provider_health_summary", lambda: {"status": "COMPLETED"})
    monkeypatch.setattr(worker_scheduler, "verify_object_store_integrity", lambda **k: {"status": "VERIFIED"})
    monkeypatch.setattr("backend.ensemble_engine.fetch_ecmwf_ifs_ensemble_slice", lambda **k: {"status": "COMPLETED"})
    monkeypatch.setattr("backend.ensemble_engine.verify_persisted_ensemble_cycles", lambda: {"status": "COMPLETED"})
    monkeypatch.setattr("backend.ensemble_engine.verify_ens_24h_precipitation_cycles", lambda: {"verified_pairs": 0})

    res = worker_scheduler.run_scheduled_cycle_tick(worker_id="stale-worker", ghcn_locations=["chennai"])
    assert res["lock_verified_before_finalize"] is False
    # Final IDLE heartbeat must be skipped when lock ownership was lost
    assert all(hb.get("status") != "IDLE" for hb in heartbeats)


def test_missed_cycle_discovery_and_bounded_catchup(monkeypatch):
    monkeypatch.setattr(
        worker_scheduler,
        "discover_missing_forecast_cycles",
        lambda lookback_hours=48: {
            "lookback_hours": lookback_hours,
            "expected_00z_cycles": ["2026-12-03T00:00:00+00:00", "2026-12-04T00:00:00+00:00"],
            "missing_gfs_00z": ["2026-12-03T00:00:00+00:00"],
            "missing_ecmwf_ifs_00z": [],
            "missing_ecmwf_ens_00z_tp": ["2026-12-04T00:00:00+00:00"],
        },
    )
    calls = []
    monkeypatch.setattr(
        worker_scheduler,
        "archive_noaa_gfs_cycle",
        lambda **k: calls.append(("gfs", k)) or {"status": "COMPLETED"},
    )
    monkeypatch.setattr(
        "backend.ensemble_engine.fetch_ecmwf_ifs_ensemble_slice",
        lambda **k: calls.append(("ens", k)) or {"status": "COMPLETED"},
    )

    rec = worker_scheduler.recover_missed_forecast_cycles(lookback_hours=48, max_cycles=1, budget_s=60.0)
    assert rec["status"] == "COMPLETED"
    assert len(rec["recovered"]) == 2  # 1 GFS + 1 ENS within max_cycles=1
    assert any(c[0] == "gfs" and c[1]["lead_hours"] == [3, 27] for c in calls)
    assert any(c[0] == "ens" and c[1]["step_hours"] in (3, 27) for c in calls)


def test_github_actions_workflow_security_and_structure():
    wf = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "monsoonverse-forecast-ingestion.yml"
    assert wf.is_file()
    txt = wf.read_text(encoding="utf-8")
    assert "workflow_dispatch:" in txt
    assert 'cron: "23 4,10,16,22 * * *"' in txt
    assert "contents: read" in txt
    assert "cancel-in-progress: false" in txt
    assert "actions/checkout@11d5960a326750d5838078e36cf38b85af677262" in txt
    assert "actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065" in txt
    assert "libeccodes-dev" in txt
    assert "--isolation subprocess" in txt
    assert "--catchup-hours 48" in txt


def test_operational_health_and_six_pop_deficits():
    health = worker_scheduler.get_operational_health()
    se = health["scheduled_execution"]
    assert se["execution_classification"] == "SCHEDULED_BATCH_RUNNER_CONFIGURED"
    assert se["scheduler_configured"] is True
    assert se["scheduler_active"] is False

    readiness = worker_scheduler.get_six_population_verification_readiness()
    assert len(readiness["populations"]) == 6
    for pop in readiness["populations"]:
        assert "deficit_cycles" in pop and "deficit_pairs" in pop
        assert pop["deficit_cycles"] == max(0, 30 - pop["init_cycles"])
        assert pop["deficit_pairs"] == max(0, 120 - pop["matched_pairs"])
