# STAGE 1.4 OPERATIONAL RELIABILITY REPORT

- **Autonomous Daemon (`wsl-daemon-auto`):** 2 consecutive ticks completed autonomously via `python3 -m backend.worker_cli --daemon --interval-seconds 2`, followed by graceful `SIGTERM` (`rc=0`).
- **Two-Process Concurrency (`wsl-conc-A` vs `wsl-conc-B`):** Exclusive DB lock (`cycle-tick-20261129-07`) enforced (`LOCK_HELD_BY_ANOTHER_WORKER`).
- **Active-Process `SIGKILL` Crash Recovery (`wsl-crash-victim` → `wsl-crash-replacement`):** `SIGKILL` (`-9`) mid-job left lock safely held for its 8s TTL, blocked `wsl-early-rep`, and allowed `wsl-crash-replacement` to recover cleanly after natural TTL expiry (`gfs: COMPLETED`, `ifs: COMPLETED`, `storage_integrity: VERIFIED`).
- **8-Job Pipeline:** GFS, ECMWF, GHCN, AWC METAR (`800` rows), observation revisions (`145`), live verification snapshot, provider health summary, and storage integrity (`16/16` verified) all operational with zero DB/archive corruption.
