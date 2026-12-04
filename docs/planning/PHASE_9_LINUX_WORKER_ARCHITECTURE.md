# Phase 9 — Linux Worker Architecture

## Decoupled Worker Design
- Heavy GRIB2 downloads and native C `eccodes` decoding execute in a dedicated Linux worker (`backend.worker_cli`) rather than Windows or short-lived serverless handlers.
- **Container Spec ([Dockerfile.worker](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/Dockerfile.worker)):** Pinned `python:3.12-slim-bookworm`, `libeccodes0`, `libeccodes-dev`, `libeccodes-tools`, `libaec0`, non-root `workeruser`, `HEALTHCHECK` via `python -m backend.worker_cli --health`.
- **Host Verification:** Because `docker` CLI is not installed on the Windows host, the worker was executed and verified directly inside **WSL2 Ubuntu (`Linux 6.18.33.2-microsoft-standard-WSL2`, `x86_64`)** with `ecCodes 2.45.0`.
