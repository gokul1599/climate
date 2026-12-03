# Stage 1 — Linux Worker Architecture

- **Container Spec ([Dockerfile.worker](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/Dockerfile.worker)):** `python:3.12-slim-bookworm`, `libeccodes0`, `libeccodes-dev`, `libeccodes-tools`, `libaec0`, non-root `workeruser`, `HEALTHCHECK` (`python -m backend.worker_cli --health`).
- **Verified Linux Runtime:** WSL2 Ubuntu (`Linux 6.18.33.2-microsoft-standard-WSL2`, `x86_64`) with `ecCodes 2.45.0`.
- **ADR Choice:** Single DB-locked persistent Python worker (`worker_cli.py` + `worker_scheduler.py`) chosen over Kafka/Celery/Kubernetes to avoid unnecessary distributed complexity.
