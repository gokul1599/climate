# Phase 9 — Observation Refresh & Maturity Report

## Multi-Station Live Refresh (`wsl-linux-worker-1`, `2026-10-15` to `2026-11-29`)
- **Bengaluru (`IN009010100`, WMO `43295`):** `101` rows parsed & persisted (`sha256: 660e9026...`).
- **Chennai (`IN020040900`), Hyderabad (`IN001080500`), Pune (`IN012190100`), Delhi (`IN022021900`), Kolkata (`IN024141500`):** `0` rows available in GHCN-Daily for `2026-10-15..2026-11-29`, demonstrating why `ghcnd-stations.txt` inventory cannot be equated with active real-time coverage.
- **Revisions:** `145` revision records preserved in `observation_revisions`.
