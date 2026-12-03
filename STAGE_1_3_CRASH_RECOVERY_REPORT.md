# STAGE 1.3 CRASH RECOVERY REPORT

## Objective
Demonstrate genuine active-process `SIGKILL` termination recovery in a safe WSL2 test harness without faking `ttl_seconds=-1` or corrupting production data.

## Test Execution & Actual Evidence (`task-6467`)
1. Started active OS worker process `wsl-crash-victim` (`--once --lock-ttl-seconds 8`).
2. Confirmed lock acquisition in Neon `worker_locks`:
   `VICTIM_LOCK_ACQUIRED: {'lock_key': 'cycle-tick-20261129-07', 'owner_id': 'wsl-crash-victim', 'expires_at_utc': 2026-11-29T07:37:15.192744+00:00}`.
3. Sent `SIGKILL` (`os.kill(victim.pid, signal.SIGKILL)`) mid-job → `VICTIM_KILLED_RC: -9`.
4. Launched immediate replacement worker `wsl-early-rep` before 8s TTL expired → safely blocked:
   `EARLY_REPLACEMENT: {"skipped": true, "reason": "LOCK_HELD_BY_ANOTHER_WORKER", "lock_key": "cycle-tick-20261129-07"}`.
5. Waited 9s for the 8s TTL to expire naturally, then launched `wsl-crash-replacement`:
   `CRASH_RECOVERY_REPLACEMENT: {"rc": 0, "worker_id": "wsl-crash-replacement", "gfs": "COMPLETED", "ifs": "COMPLETED", "storage_integrity": "VERIFIED"}`.

## Final Status
- **Gate G8:** `PASS` (real `SIGKILL` termination, abandoned lock safety, natural TTL expiry takeover, idempotent completion, and verified storage integrity).
