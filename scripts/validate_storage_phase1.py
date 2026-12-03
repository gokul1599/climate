"""Reproducible Phase 1 storage validation: Neon PostgreSQL + PostGIS check + Object Store I/O benchmark.

Never prints connection secrets and rolls back/cleans temporary benchmark artifacts cleanly.
"""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend import db
from backend.storage import LocalArtifactObjectStore, get_storage_status


def run_benchmark() -> dict:
    report: dict = {
        "neon_configured": db.is_db_configured(),
        "pool_status": None,
        "postgres_version": None,
        "postgis_available_in_catalog": None,
        "postgis_enabled": None,
        "metadata_read_ms": None,
        "metadata_tx_write_rollback_ms": None,
        "object_store_local": get_storage_status(),
        "tensor_payload_benchmark": {},
        "blockers": [],
    }

    if db.is_db_configured():
        t0 = time.perf_counter()
        role_safety = db.verify_runtime_role_safety()
        with db._acquire_connection(user_id="anonymous-local", bypass_rls=False) as conn:
            ver_row = conn.fetch_one("SELECT version() AS ver")
            ext_avail = conn.fetch_one(
                "SELECT default_version, installed_version FROM pg_available_extensions WHERE name = 'postgis'"
            )
            t1 = time.perf_counter()
            run_row = conn.fetch_one("SELECT COUNT(*) AS n FROM simulation_runs")
            read_ms = (time.perf_counter() - t1) * 1000.0

            # Measure transactional metadata write round-trip and immediately roll back cleanly
            t2 = time.perf_counter()
            cur = conn._conn.cursor()
            cur.execute(
                "CREATE TEMP TABLE IF NOT EXISTS _mv_phase1_bench (id INT, label TEXT) ON COMMIT DROP"
            )
            cur.execute("INSERT INTO _mv_phase1_bench VALUES (1, 'bench-meta')")
            cur.close()
            conn._conn.rollback()
            write_rb_ms = (time.perf_counter() - t2) * 1000.0

        report["pool_status"] = db.get_pool_status()
        report["runtime_role"] = role_safety
        report["postgres_version"] = ver_row["ver"] if ver_row else None
        report["postgis_available_in_catalog"] = (
            ext_avail["default_version"] if ext_avail else None
        )
        report["postgis_enabled"] = bool(ext_avail and ext_avail.get("installed_version"))
        report["metadata_read_ms"] = round(read_ms, 2)
        report["metadata_tx_write_rollback_ms"] = round(write_rb_ms, 2)
        report["simulation_run_count"] = int(run_row["n"]) if run_row else 0
        db.close_db_pool()
    else:
        report["blockers"].append("Neon DATABASE_URL not set; live Postgres timings skipped.")

    # Benchmark LocalArtifactObjectStore vs raw tensor payload (10 days x 6 vars x 32 x 36 float32)
    sample_tensor = np.random.default_rng(42).normal(size=(10, 6, 32, 36)).astype(np.float32)
    raw_bytes = sample_tensor.tobytes()
    with tempfile.TemporaryDirectory() as tmpd:
        store = LocalArtifactObjectStore(tmpd)
        t_put0 = time.perf_counter()
        ref = store.put_bytes("bench/rollout_10x6x32x36.f32", raw_bytes)
        put_ms = (time.perf_counter() - t_put0) * 1000.0

        t_get0 = time.perf_counter()
        loaded = store.get_bytes("bench/rollout_10x6x32x36.f32")
        get_ms = (time.perf_counter() - t_get0) * 1000.0

    assert hashlib.sha256(loaded).hexdigest() == ref.sha256
    report["tensor_payload_benchmark"] = {
        "tensor_shape": list(sample_tensor.shape),
        "bytes": ref.byte_size,
        "equivalent_relational_rows_if_flattened": int(np.prod(sample_tensor.shape)),
        "local_put_ms": round(put_ms, 3),
        "local_get_ms": round(get_ms, 3),
        "s3_live_benchmark_blocked": not bool(report["object_store_local"]["s3_configured"]),
    }
    if not report["object_store_local"]["s3_configured"]:
        report["blockers"].append(
            "MONSOONVERSE_S3_BUCKET not configured; S3/R2 live upload latency measured only against LocalArtifactObjectStore."
        )
    return report


if __name__ == "__main__":
    print(json.dumps(run_benchmark(), indent=2))
