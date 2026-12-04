# STAGE 2.1L — FINAL RELEASE FILE MANIFEST

**Reconciliation Date**: `2026-12-04`
**Branch**: `feature/conversational-location-explorer` (`HEAD`: `5a3abf997ecfdd1f55190ed497e579318321be69`)
**Total Approved Selective-Staging Scope**: **`33` files** (`10` meaningful tracked modifications + `23` untracked release files).
**Strictly Excluded**: **`88`** WSL2 CRLF-only working-tree files (zero changes under Windows `git.exe` or `git diff --ignore-cr-at-eol`).

---

## 1. Tracked Meaningful Modifications (`10` Files — INCLUDE)

| # | Exact Path | Git Status | Category | Reason for Inclusion | Required for App Op? | Required for Audit? | Dependencies |
| :-: | :--- | :---: | :--- | :--- | :---: | :---: | :--- |
| 1 | `backend/providers/ghcn_observation_adapter.py` | `M` | Backend | Bounded HTTP timeouts, retries & 30s deadline | Yes | Yes | `worker_scheduler.py` |
| 2 | `backend/providers/wmo_synop_precip_adapter.py` | `M` | Backend | WMO Table 3590 trace (`990`), Sec 3 `7R24`, India `6RRR/` | Yes | Yes | `forecast_matcher.py` |
| 3 | `backend/providers/ecmwf_grib_decoder.py` | `M` | Backend | Reads `stepType`/`startStep`/`endStep`/`stepRange`/`paramId` | Yes | Yes | `forecast_matcher.py`, `ensemble_engine.py` |
| 4 | `backend/forecast_matcher.py` | `M` | Backend | Metadata-driven `reconstruct_24h_tp_interval` | Yes | Yes | `ecmwf_grib_decoder.py`, `wmo_synop_precip_adapter.py` |
| 5 | `backend/ensemble_engine.py` | `M` | Backend | ENS `tp` 24h reconstruction & `pf`-only verification | Yes | Yes | `ecmwf_grib_decoder.py`, `011` migration |
| 6 | `backend/worker_cli.py` | `M` | Backend | `--provider`, `--execution-id`, `--isolation`, `--catchup-hours` | Yes | Yes | `worker_scheduler.py`, ingestion workflow |
| 7 | `backend/worker_scheduler.py` | `M` | Backend | Subprocess `killpg` isolation, stale-lock guard, catch-up | Yes | Yes | `worker_cli.py`, `010` migration |
| 8 | `dashboard/src/pages/ForecastTrustCenterPage.tsx` | `M` | Frontend | 6-population readiness table, `Deficit`, worker health UI | Yes | Yes | Backend readiness/health APIs |
| 9 | `tests/test_stage2_1e_precip_and_worker.py` | `M` | Test | Updated for tuple `decode_wmo_rrr_mm` & interval metadata | No | Yes | `wmo_synop_precip_adapter.py` |
| 10 | `STAGE_2_COMPLETION_TRACKER.md` | `M` | Tracker | Canonical Stage 2 ledger updated through Stage 2.1L | No | Yes | All Stage 2.1F–2.1L reports |

---

## 2. Untracked New Release Files (`23` Files — INCLUDE)

### A. Core CI Workflow & Automated Tests (`5` Files)
| # | Exact Path | Git Status | Category | Reason for Inclusion | Required for App Op? | Required for Audit? | Dependencies |
| :-: | :--- | :---: | :--- | :--- | :---: | :---: | :--- |
| 11 | `.github/workflows/monsoonverse-forecast-ingestion.yml` | `??` | Workflow | Scheduled batch runner (`refs/heads/main` guard, SHA-pinned, step-scoped secrets) | Yes (Automation) | Yes | `worker_cli.py`, 6 repo secrets |
| 12 | `tests/test_stage2_1f_worker_and_precip_audit.py` | `??` | Test | WMO SYNOP trace/zero/measurable & `reconstruct_24h_tp_interval` tests | No | Yes | `forecast_matcher.py`, `wmo_synop_precip_adapter.py` |
| 13 | `tests/test_stage2_1g_resilience_and_ens_tp.py` | `??` | Test | Provider timeout isolation, India SYNOP, ENS `tp`, bias tests | No | Yes | `ensemble_engine.py`, `worker_scheduler.py` |
| 14 | `tests/test_stage2_1h_autonomous_accumulation.py` | `??` | Test | Subprocess `killpg`, lock guard, catch-up, workflow structure tests | No | Yes | `worker_scheduler.py`, workflow YAML |
| 15 | `tests/test_stage2_1j_release_security.py` | `??` | Test | Workflow trigger/ref 6-case matrix & secret-scoping tests | No | Yes | Workflow YAML |

### B. Stage 2.1F–2.1J Reports, Checklists & Inventories (`10` Files)
| # | Exact Path | Git Status | Category | Inclusion Decision & Reason | Required for App Op? | Required for Audit? |
| :-: | :--- | :---: | :--- | :--- | :---: | :---: |
| 16 | `STAGE_2_1F_ALWAYS_ON_WORKER_AND_PRECIPITATION_VERIFICATION_REPORT.md` | `??` | Stage Report | **INCLUDE** — Stage 2.1F verification record | No | Yes |
| 17 | `STAGE_2_1G_WORKER_RESILIENCE_ENS_PRECIPITATION_REPORT.md` | `??` | Stage Report | **INCLUDE** — Stage 2.1G verification record | No | Yes |
| 18 | `STAGE_2_1H_AUTONOMOUS_FORECAST_ACCUMULATION_REPORT.md` | `??` | Stage Report | **INCLUDE** — Stage 2.1H verification record | No | Yes |
| 19 | `STAGE_2_1I_GITHUB_ACTIONS_SECRET_INVENTORY.md` | `??` | Audit Doc | **INCLUDE** — Verified 6-secret inventory | No | Yes |
| 20 | `STAGE_2_1I_OWNER_ACTIVATION_CHECKLIST.md` | `??` | Audit Doc | **INCLUDE** — Historical Stage 2.1I checklist (superseded by 2.1L) | No | Yes |
| 21 | `STAGE_2_1I_RELEASE_READINESS_AND_ACTIVATION_REPORT.md` | `??` | Stage Report | **INCLUDE** — Stage 2.1I release audit report | No | Yes |
| 22 | `STAGE_2_1J_EXACT_RELEASE_FILE_MANIFEST.md` | `??` | Audit Doc | **INCLUDE** — Stage 2.1J manifest (superseded by 2.1L) | No | Yes |
| 23 | `STAGE_2_1J_OWNER_ACTIVATION_CHECKLIST.md` | `??` | Audit Doc | **INCLUDE** — Stage 2.1J checklist (superseded by 2.1L) | No | Yes |
| 24 | `STAGE_2_1J_PUBLICATION_PACKAGE.md` | `??` | Audit Doc | **INCLUDE** — Stage 2.1J PR package (superseded by 2.1L) | No | Yes |
| 25 | `STAGE_2_1J_RELEASE_SECURITY_AND_ACTIVATION_REPORT.md` | `??` | Stage Report | **INCLUDE** — Stage 2.1J security audit report | No | Yes |

### C. Stage 2.1K Audit Documents (`4` Files — Explicitly Included)
| # | Exact Path | Git Status | Category | Inclusion Decision & Reason | Required for App Op? | Required for Audit? |
| :-: | :--- | :---: | :--- | :--- | :---: | :---: |
| 26 | `STAGE_2_1K_FULL_BRANCH_INTEGRATION_AUDIT.md` | `??` | Audit Doc | **INCLUDE** — Resolves full `522`-file PR scope & CRLF root cause | No | Yes |
| 27 | `STAGE_2_1K_PULL_REQUEST_SCOPE_MANIFEST.md` | `??` | Audit Doc | **INCLUDE** — Documents `origin/main...HEAD` breakdown | No | Yes |
| 28 | `STAGE_2_1K_GIT_HYGIENE_AND_WORKTREE_AUDIT.md` | `??` | Audit Doc | **INCLUDE** — Documents Windows vs WSL2 `core.autocrlf` proof | No | Yes |
| 29 | `STAGE_2_1K_PRE_PUBLICATION_BLOCKER_REGISTER.md` | `??` | Audit Doc | **INCLUDE** — Records Stage 2.1K gate & blocker status | No | Yes |

### D. Stage 2.1L Final Owner Package (`4` Files — Explicitly Included)
| # | Exact Path | Git Status | Category | Inclusion Decision & Reason | Required for App Op? | Required for Audit? |
| :-: | :--- | :---: | :--- | :--- | :---: | :---: |
| 30 | `STAGE_2_1L_FINAL_RELEASE_FILE_MANIFEST.md` | `??` | Audit Doc | **INCLUDE** — Authoritative 33-file release manifest | No | Yes |
| 31 | `STAGE_2_1L_PR_INTEGRATION_STRATEGY.md` | `??` | Audit Doc | **INCLUDE** — Option A vs B vs C strategy & migration inventory | No | Yes |
| 32 | `STAGE_2_1L_FINAL_OWNER_ACTIVATION_CHECKLIST.md` | `??` | Audit Doc | **INCLUDE** — Authoritative owner activation checklist | No | Yes |
| 33 | `STAGE_2_1L_RELEASE_BLOCKER_REGISTER.md` | `??` | Audit Doc | **INCLUDE** — Authoritative pre-merge blocker register | No | Yes |

---

## 3. Explicitly Excluded Files
- **`88` WSL2 CRLF-Only Working-Tree Files**: Zero content changes (`git diff --ignore-cr-at-eol --name-only` omits all `88`, Windows `git.exe` omits all `88`). **Never run `git add -A` or `git add .`**.
- **`.env` / Local Secrets**: Untracked and gitignored; `git ls-files .env*` contains only `.env.example`.
