# MonsoonVerse — Branch Comparison Matrix

**Baseline (`main` / `origin/main`):** `b42329875f1e8b5544d8cf694329d4ecb4123d43`

---

## 1. Branch Topology & Ahead/Behind Matrix (`git rev-list --left-right --count main...<branch>`)

| Branch | Where | HEAD SHA | Behind `main` | Ahead `main` | Parent Chain / Relationship | Already Included In |
|---|---|---|---:|---:|---|---|
| `main` / `origin/main` | Local + GitHub | `b423298` | `0` | `0` | Frozen baseline | All branches below except historical `07bf094` |
| `feat/neon-persistence` | Local + GitHub | `b423298` | `0` | `0` | Exact same commit as `main` | `main` |
| `improve/forecast-skill-and-readiness` | Local + GitHub | `07bf094` | `3` | `0` | Early ancestor behind `main` | `main` |
| `qa/monsoonverse-100-percent` | Local only | `479843b` | `0` | `1` | Child of `b423298` (`main`) | `completion/mission-100`, `research/operation-70-70`, `ui/dashboard-spec-completion`, `release/final-integration` |
| `completion/mission-100` | Local only | `a85695c` | `0` | `3` | `b423298 -> 479843b -> 1e3dd19 -> a85695c` (`LocalResNet-v3`) | `research/operation-70-70`, `ui/dashboard-spec-completion`, `release/final-integration` |
| `research/operation-70-70` | Local + GitHub | `f368871` | `0` | `4` | `a85695c -> f368871` (`LocalResNet-v4`) | `ui/dashboard-spec-completion`, `release/final-integration` |
| `maintenance/claude-bugfixes` | Local worktree (`MonsoonVerse-BackendAudit`) | `f368871` | `0` | `4` | Identical HEAD to `f368871` (2 untracked audit `.md` files only) | `f368871` |
| `ui/dashboard-spec-completion` | Local only | `1eaba01` | `0` | `5` | `f368871 -> 1eaba01` (`39` UI/doc/report files) | `release/final-integration` |
| `release/final-integration` *(HEAD)* | Local only | `5e3bcae` | `0` | `8` | `1eaba01 -> ee3bbff -> 04e9243 -> 5e3bcae` (prior integrated release pass) | N/A (latest local integration) |
| `maintenance/devin-bugfixes` | Not in local repo or `origin` | N/A | N/A | N/A | Referenced in `Downloads\DEVIN_*.md` only | Logic reconciled in `release/final-integration` (`04e9243`) |

---

## 2. File-Domain Breakdown Across Active Candidate Chains

| Key Path / Area | `main` (`b423298`) -> `f368871` (`operation-70-70`) | `f368871` -> `1eaba01` (`ui/dashboard-spec-completion`) | `1eaba01` -> `5e3bcae` (`release/final-integration`) |
|---|---|---|---|
| `artifacts/local_resnet_v4/` | **Added** (`model.pt`, `climatology.npy`, `manifest.json`, `norm_stats.json`, `static_fields.npz`, `stats.json`, `uncertainty_bands.json`) | Unchanged (`0` files) | Unchanged (`0` files) |
| `ml/local_resnet_v3/inference.py` | **Added** (`155` lines, `1 <= n_steps <= 14`) | Unchanged (`0` files) | Unchanged (`0` files) |
| `backend/api.py` | Modified (`479843b`, `a85695c`, `f368871` — total `76` lines changed vs `main`) | Unchanged (`0` files) | Hardened (`20 MB` cap, active asset check, save validator, `GET/POST /health`, safe predictor error mapping) |
| `backend/validation.py` | Modified in `479843b` (`16` lines — still `steps 1..30`, un-clamped `-1e-3..0`) | Unchanged (`0` files) | Fixed (`MAX_STEPS = 14`, negative-tp epsilon clamp `[-1e-3, 0)->0.0`, `validate_save_simulation_payload`) |
| `backend/model_loader.py` | **Added** in `a85695c` + updated `f368871` (`92` lines) | Unchanged (`0` files) | Hardened (`resolve_variant` raises `ValueError` on unknown variant, `required_asset_paths()`, cached SHA) |
| `backend/db.py` | Unchanged vs `b423298` on `f368871` | Unchanged (`0` files) | Hardened (`ImportError`-only `psycopg` fallback; default `model_version` updated to `MonsoonVerse-LocalResNet-v4`) |
| `serve.py` & `monsoon_r1/` | `serve.py` unchanged; `monsoon_r1` is installed package (not tracked inside repo) | Unchanged | Unchanged |
| `dashboard/` | Modified in `479843b`, `a85695c`, `f368871` (`3` lines) | **35 files changed** (`climateDisplay.ts`, `ForecastPlaybackControls.tsx`, `GridCellInspector.tsx`, `ScenarioComparison.tsx`, tests, etc.) | Unchanged (`0` files touched) |
| `evaluation/` & `tests/` | Added v3/v4 evaluation scripts + `test_api_upgrades.py`, `test_local_resnet_v3.py`, `test_regression_fixes.py` | `dashboard/src/__tests__/` (`14` unit tests added) | Added `tests/test_release_reliability.py` (`7` tests, `32` total pytests pass) |
| `README.md` & `brief.pdf` | Unchanged since `main` (`b423298`, stale `ClimResCNN`) | Unchanged (`0` files) | Rebuilt for `LocalResNet-v4` (`65.56/70`), dashboard & hardened API (`brief.pdf` exact 2 pages, `8,012` B) |

**Conflicts Across Linear History (`main -> f368871 -> 1eaba01 -> 5e3bcae`):** **ZERO merge conflicts**, because each branch descends strictly linearly with cleanly disjoint file domains (`1eaba01` touches UI/docs only; `5e3bcae` touches backend/deps/docs/reports only).
