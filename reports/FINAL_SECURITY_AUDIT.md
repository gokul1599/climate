# MonsoonVerse — Final Security & Dependency Audit Report (Phase 5)

**Date:** `2026-11-27`  
**Branch:** `release/final-integration`

---

## 1. Dependency Vulnerability & Pin Audit

| Stack | Finding / Verification | Action Taken | Final Status |
|---|---|---|---|
| **Python (`requirements.txt`, `Dockerfile`, `.venv`)** | `Dockerfile` pinned `torch==2.5.1` (CVE-2025-32434 affects PyTorch `< 2.6.0`), and `requirements.txt` used `torch>=2.2` without `pg8000` or `python-dotenv`. `.venv` runs `torch 2.15.0+cpu`, `fastapi 0.165.0`, `numpy 2.5.5`. | Updated `requirements.txt` and `Dockerfile` to require `"torch>=2.6.0"` and added `"pg8000>=1.31"` + `"python-dotenv>=1.0"`. | **PASS** |
| **Frontend (`dashboard/`)** | Ran `npm audit --omit=dev` inside `dashboard/`. | Verified live output: **`found 0 vulnerabilities`**. | **PASS** |

---

## 2. Secrets, Git Tracking & Configuration Hygiene

- Checked `git ls-files .env .env.local "*.pem" "*.key"` -> **empty** (`.env` and `.env.local` are ignored via `.gitignore`).
- Scanned `backend/*.py`, `ml/**/*.py`, `impact/*.py`, `serve.py`, `dashboard/src/**/*.{ts,tsx}` for connection strings (`postgresql://`, `neondb_owner`, `npg_`, `sk-*`, `AKIA*`) -> **0 hits**.
- Confirmed `.gitignore` excludes `.venv/`, `.env*`, `__pycache__/`, `node_modules/`, `dashboard/dist/`, `*.nc`, `*.grib*`, and `artifacts/experiments/**/*.{pt,npy,npz}`.

---

## 3. API Attack Surface, CORS & DB Security Controls

- **CORS (`backend/api.py`):** Explicit local development origins (`localhost`/`127.0.0.1` ports `5173`, `4173`, `8000`) plus opt-in `ALLOWED_ORIGINS`, `allow_credentials=False`, restricted HTTP methods (`GET, POST, PATCH, DELETE, OPTIONS`) and headers (`Content-Type, Authorization`).
- **Payload & DoS Guards (`backend/api.py`, `backend/validation.py`):**
  - `/simulate` enforces `MAX_SIMULATE_BODY_BYTES = 20 MB` via both `Content-Length` header and raw request body size (`HTTP 413`).
  - `decode_array` caps decoded `b64` tensor size (`20_000_000` elements) and validates exact byte lengths and shapes.
  - `validate_save_simulation_payload()` validates field types, bounded lengths, `steps` `1..14`, non-negative `inference_ms`, and recursive finite JSON numbers (`HTTP 422`) prior to any PostgreSQL query.
- **Error Sanitization & Fail-Closed Design:**
  - Unknown `MONSOONVERSE_MODEL_VARIANT` fails closed (`ValueError`) rather than silently downgrading model quality.
  - Predictor `ValueError` maps to `HTTP 422`; unexpected invalid rollout `RuntimeError` maps to `HTTP 500` with fixed non-leaking message `"Model produced an invalid rollout"`.
  - `_connect()` in `backend/db.py` falls back from `psycopg` to `pg8000` strictly on `ImportError`, preserving parameterized SQL placeholders (`%s`) across all DB queries and ensuring genuine `psycopg` errors are never masked.
- **Container User (`Dockerfile`):** Runs as non-root `appuser` (`useradd --create-home --shell /usr/sbin/nologin appuser`).
