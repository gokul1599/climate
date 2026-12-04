"""Phase 9 Linux Forecast Worker CLI (`--health`, `--once`, `--daemon`)."""
from __future__ import annotations

import argparse
import json
import signal
import sys
import time

from dotenv import load_dotenv

from backend.providers.ecmwf_grib_decoder import inspect_eccodes_runtime
from backend.worker_scheduler import record_worker_heartbeat, run_scheduled_cycle_tick, run_single_provider_step

_RUNNING = True


def _handle_sig(_signum: int, _frame: object) -> None:
    global _RUNNING
    _RUNNING = False


def main() -> int:
    load_dotenv(".env")
    load_dotenv(".env.neon-storage.local", override=False)
    parser = argparse.ArgumentParser(description="MonsoonVerse Linux Forecast & Verification Worker")
    parser.add_argument("--health", action="store_true", help="Check ecCodes and DB readiness and exit")
    parser.add_argument("--once", action="store_true", help="Run a single scheduled cycle tick and exit")
    parser.add_argument("--daemon", action="store_true", help="Run continuously on interval")
    parser.add_argument("--interval-seconds", type=int, default=3600)
    parser.add_argument("--lock-ttl-seconds", type=int, default=600)
    parser.add_argument("--worker-id", type=str, default="linux-worker-1")
    parser.add_argument("--provider", type=str, default=None, help="Run a single provider job (subprocess isolation)")
    parser.add_argument("--execution-id", type=str, default=None, help="Parent execution ID for traceability")
    parser.add_argument("--isolation", type=str, choices=["subprocess", "cooperative"], default="subprocess")
    parser.add_argument("--catchup-hours", type=int, default=48, help="Lookback hours for missed-cycle recovery (0 disables)")
    args = parser.parse_args()

    if args.health:
        ecc = inspect_eccodes_runtime()
        print(json.dumps({"status": "ok", "eccodes": ecc}))
        return 0 if ecc.get("available") else 1

    signal.signal(signal.SIGINT, _handle_sig)
    signal.signal(signal.SIGTERM, _handle_sig)

    if args.provider:
        res = run_single_provider_step(args.provider)
        if args.execution_id and isinstance(res, dict):
            res.setdefault("parent_execution_id", args.execution_id)
        print(json.dumps(res, default=str), flush=True)
        return 0 if str(res.get("status", "COMPLETED")).upper() != "FAILED" else 1

    if args.once or not args.daemon:
        res = run_scheduled_cycle_tick(
            worker_id=args.worker_id,
            lock_ttl_seconds=args.lock_ttl_seconds,
            isolation_mode=args.isolation,
            catchup_hours=args.catchup_hours,
        )
        print(json.dumps(res, default=str), flush=True)
        return 1 if res.get("execution_status") == "FAILED" else 0

    t_start = time.monotonic()
    while _RUNNING:
        res = run_scheduled_cycle_tick(worker_id=args.worker_id, lock_ttl_seconds=args.lock_ttl_seconds)
        print(json.dumps({"daemon_tick": True, "worker_id": args.worker_id, "result": res}, default=str), flush=True)
        record_worker_heartbeat(
            worker_id=args.worker_id,
            status="IDLE",
            uptime_seconds=time.monotonic() - t_start,
        )
        for _ in range(args.interval_seconds):
            if not _RUNNING:
                break
            time.sleep(1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
