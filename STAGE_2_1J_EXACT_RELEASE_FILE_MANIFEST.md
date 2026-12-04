# STAGE 2.1J — EXACT RELEASE FILE MANIFEST

## 1. Resolution of Stage 2.1I Untracked File-Count Discrepancy
Stage 2.1I reported `7` untracked files (the pre-Stage 2.1I count: `1` workflow + `3` reports `2.1F..2.1H` + `3` test files `test_stage2_1f..1h*.py`) and `8` new release files in its activation checklist before its own 3 reports were written.

Using `git diff --ignore-space-at-eol --name-only`, `git diff --name-only`, and `git ls-files --others --exclude-standard`, the exact working-tree breakdown is:
- **List A (Tracked Meaningful Modifications)**: **10** files
- **List B (New Untracked Release Files)**: **15** files (`1` workflow + `4` test files + `10` Stage 2.1F–2.1J report/manifest/checklist files, including the 4 Stage 2.1J docs)
- **List C (Tracked CRLF / Line-Ending-Only Noise)**: **88** files (MUST NOT BE STAGED)

---

## 2. List A — Tracked Files with Meaningful Content Modifications (10 Files)

| # | Path | Status | Size (B) | Stage | Reason for Inclusion | Secrets / Generated? |
| :--- | :--- | :---: | :---: | :---: | :--- | :---: |
| 1 | `backend/providers/ghcn_observation_adapter.py` | `M` | 15,345 | 2.1G | Bounded `requests.get(timeout=(8,15), stream=True)` + retries + `30s` deadline | No |
| 2 | `backend/providers/wmo_synop_precip_adapter.py` | `M` | 14,981 | 2.1F/2.1G | WMO Code Table 3590 trace (`990`), Sec 3 `7R24`, India `6RRR/` coding & `YYGGiw` | No |
| 3 | `backend/providers/ecmwf_grib_decoder.py` | `M` | 11,584 | 2.1F | Reads `stepType`, `startStep`, `endStep`, `stepRange`, `paramId` from `eccodes` | No |
| 4 | `backend/forecast_matcher.py` | `M` | 28,457 | 2.1F | Metadata-driven `reconstruct_24h_tp_interval` fixing GFS 4× double-counting | No |
| 5 | `backend/ensemble_engine.py` | `M` | 59,122 | 2.1G | `reconstruct_ens_24h_tp_members` & `verify_ens_24h_precipitation_cycles` (`pf`-only) | No |
| 6 | `backend/worker_cli.py` | `M` | 3,353 | 2.1H | `--provider`, `--execution-id`, `--isolation subprocess\|cooperative`, `--catchup-hours` | No |
| 7 | `backend/worker_scheduler.py` | `M` | 54,886 | 2.1F–2.1H | Subprocess `killpg` isolation, `is_lock_owned_by`, `discover_missing_forecast_cycles`, `recover_missed_forecast_cycles`, `head_only` UI health | No |
| 8 | `dashboard/src/pages/ForecastTrustCenterPage.tsx` | `M` | 53,715 | 2.1F–2.1H | Displays `scheduled_execution`, `latest_execution`, SYNOP counts, `Deficit` column | No |
| 9 | `tests/test_stage2_1e_precip_and_worker.py` | `M` | 5,374 | 2.1F | Updated for tuple `decode_wmo_rrr_mm` & interval metadata | No |
| 10 | `STAGE_2_COMPLETION_TRACKER.md` | `M` | 5,266+ | 2.1F–2.1J | Stage 2 completion ledger | No |

---

## 3. List B — New Untracked Files Required for the Release (15 Files)

| # | Path | Status | Stage | Reason for Inclusion | Secrets / Generated? |
| :--- | :--- | :---: | :---: | :--- | :---: |
| 1 | `.github/workflows/monsoonverse-forecast-ingestion.yml` | `??` | 2.1H/2.1J | Scheduled batch workflow (`refs/heads/main` guard, SHA-pinned, `contents: read`) | No |
| 2 | `tests/test_stage2_1f_worker_and_precip_audit.py` | `??` | 2.1F | WMO SYNOP trace/zero/measurable & `reconstruct_24h_tp_interval` tests | No |
| 3 | `tests/test_stage2_1g_resilience_and_ens_tp.py` | `??` | 2.1G | Provider timeout isolation, India SYNOP, ENS `tp`, signed bias tests | No |
| 4 | `tests/test_stage2_1h_autonomous_accumulation.py` | `??` | 2.1H | Subprocess `killpg`, stale lock guard, missed-cycle catchup, workflow structure tests | No |
| 5 | `tests/test_stage2_1j_release_security.py` | `??` | 2.1J | Trigger/ref 6-case matrix & secret-scoping tests | No |
| 6 | `STAGE_2_1F_ALWAYS_ON_WORKER_AND_PRECIPITATION_VERIFICATION_REPORT.md` | `??` | 2.1F | Stage 2.1F verification report | No |
| 7 | `STAGE_2_1G_WORKER_RESILIENCE_ENS_PRECIPITATION_REPORT.md` | `??` | 2.1G | Stage 2.1G verification report | No |
| 8 | `STAGE_2_1H_AUTONOMOUS_FORECAST_ACCUMULATION_REPORT.md` | `??` | 2.1H | Stage 2.1H verification report | No |
| 9 | `STAGE_2_1I_GITHUB_ACTIONS_SECRET_INVENTORY.md` | `??` | 2.1I | Verified 6-secret inventory | No |
| 10 | `STAGE_2_1I_OWNER_ACTIVATION_CHECKLIST.md` | `??` | 2.1I | Stage 2.1I owner checklist | No |
| 11 | `STAGE_2_1I_RELEASE_READINESS_AND_ACTIVATION_REPORT.md` | `??` | 2.1I | Stage 2.1I release audit report | No |
| 12 | `STAGE_2_1J_EXACT_RELEASE_FILE_MANIFEST.md` | `??` | 2.1J | Exact reconciled release manifest | No |
| 13 | `STAGE_2_1J_PUBLICATION_PACKAGE.md` | `??` | 2.1J | Selective staging & PR package | No |
| 14 | `STAGE_2_1J_OWNER_ACTIVATION_CHECKLIST.md` | `??` | 2.1J | Final 11-step owner activation checklist | No |
| 15 | `STAGE_2_1J_RELEASE_SECURITY_AND_ACTIVATION_REPORT.md` | `??` | 2.1J | Stage 2.1J final audit report | No |

---

## 4. List C — Tracked Files with Only CRLF / Line-Ending Differences (88 Files — DO NOT STAGE)
All 88 remaining `M` files in `git status --short` (`.gitattributes`, `.gitignore`, `LICENSE`, `NOTICE`, `analysis/data_summary.md`, `artifacts/**/*.json`, `dashboard/package*.json`, `dashboard/src/*` excluding `ForecastTrustCenterPage.tsx`, `data_pipeline/metadata.json`, `docs/*.md`, `evaluation/*`, `experiments/*`, `ml/*`, `pyproject.toml`, `reports/*`, `tests/test_db.py`) show **zero** changes under `git diff --ignore-space-at-eol --name-only` and must **never** be staged.
