# STAGE 1.3 FINAL BLOCKERS REPORT

## Stage 1 Acceptance Gate Scorecard (G1–G15)
| Gate | Requirement | Status | Evidence / Blocker |
| :- | :--- | :---: | :--- |
| G1 | Linux worker builds & runs in actual container | `BLOCKED` | Docker Desktop / Engine / Podman not installed on Windows or WSL2. |
| G2 | Real GFS & ECMWF GRIB files decode inside container | `BLOCKED` | Blocked by G1 (verified on native WSL2 Ubuntu `ecCodes 2.45.0` instead). |
| G3 | Durable object storage live-connected | `BLOCKED` | `MONSOONVERSE_S3_BUCKET` & R2/S3 credentials unset in `.env` (`DEV_LOCAL_ONLY`). |
| G4 | Real GFS & ECMWF artifacts upload, download & pass SHA-256 | `BLOCKED` | Blocked by G3 (adapter hardened & mocked tests pass). |
| G5 | Stored objects retrievable after worker/container replacement | `BLOCKED` | Blocked by G3 (local `16/16` artifacts / `39,533,467` bytes verified). |
| G6 | Autonomous scheduling demonstrated | `PASS` | `worker_cli.py --daemon` completed 2 autonomous ticks + `SIGTERM` `rc=0`. |
| G7 | Two concurrent workers safely coordinated | `PASS` | `wsl-conc-A` & `wsl-conc-B`: `LOCK_HELD_BY_ANOTHER_WORKER` verified. |
| G8 | Unexpected active-worker termination & restart recovery | `PASS` | `SIGKILL` (`-9`) on `wsl-crash-victim` + natural 8s TTL expiry + `wsl-crash-replacement` recovery. |
| G9 | Forecast observation matching scientifically audited | `PASS` | METAR `raw_ob`, `:00Z` tolerance, `0.25°` spatial distances, GHCN `SFLAG='2'` gate audited. |
| G10 | Pooled & per-lead verification metrics reproducible | `PASS` | `per_lead`, `per_station`, `lead_mixing_warning`, HTTP `422` for invalid leads. |
| G11 | Confidence intervals & sample limits correctly represented | `PASS` | `EXPLORATORY_CLUSTER_LIMITED` + `effective_clusters` (`5` timestamps, `2` runs). |
| G12 | Operations & Trust Center reflect actual health | `PASS` | `capability_matrix`, `DEV_LOCAL_ONLY`, and `—`/`0` rendering verified. |
| G13 | Full backend, frontend, build & validator checks pass | `PASS` | `101` pytest, `69` Vitest, `vite build`, `repo_scan`, `schema_validator` passed. |
| G14 | Frozen model hashes remain unchanged | `PASS` | All 3 SHA-256 hashes unchanged. |
| G15 | Security & data-integrity checks pass | `PASS` | `0` bundle secret leaks, `.env.example` placeholders, Neon integrity verified. |

## Overall Stage 1 Decision
**`STAGE_1_PARTIAL_CLOSEOUT_EXTERNAL_INFRA_BLOCKED`**

## Smallest Next Actions to Unblock G1–G5
1. Install Docker Desktop (WSL2 integration) or Docker Engine/Podman in WSL2 and run `docker build -f Dockerfile.worker -t monsoonverse-worker:stage1.3 .` + `docker run --rm --env-file .env monsoonverse-worker:stage1.3 python -m backend.worker_cli --once --worker-id docker-worker-1`.
2. Create a Cloudflare R2 (or AWS S3) bucket + API token, set `MONSOONVERSE_S3_BUCKET`, `MONSOONVERSE_S3_ENDPOINT`, `MONSOONVERSE_S3_ACCESS_KEY_ID`, `MONSOONVERSE_S3_SECRET_ACCESS_KEY` in `.env`, and run a live upload/restart/checksum verification.
