# MonsoonVerse — Model & Contract Protection Audit

**Verification Scope:** Protected checkpoint integrity, R1 horizon enforcement across branches, official `monsoon_r1` package integrity, and dashboard isolation.

---

## 1. Protected Checkpoints Integrity (`artifacts/`)

Verified identical Git blob (`984ce658b0b81b8bcfa0cbec631ed935c1e7efab`) across `f368871`, `1eaba01`, and `5e3bcae`, matching exact disk SHA-256:

| Checkpoint | Expected / Verified SHA-256 | Verified Across | Status |
|---|---|---|---|
| `artifacts/local_resnet_v4/model.pt` | `5773532aca4b9d59f335aa6e547f3f19ba6ff685ea028ac27f7e6d4d3edfa6f4` | Disk + `f368871` + `1eaba01` + `5e3bcae` | **INTACT (Exact Match)** |
| `artifacts/local_resnet_v3/model.pt` | `9be5ff49724110b3be1483eaa130a6155dda30a96432f98bfbe1f917f62a0c3e` | `a85695c..5e3bcae` | **INTACT** |
| `artifacts/model.pt` (`ClimResCNN`) | `1eba8c5c2f09aa83f98b071872296eae94c83bf255c48216874db00eeaf1b208` | `main..5e3bcae` | **INTACT** |

---

## 2. Official 14-Day Horizon & Validation Status Across Branches

Inspected `monsoon_r1.contract` (`MAX_STEPS = 14`, `SCORE_STEPS = 10`) and compared against `ml/local_resnet_v3/inference.py` + `backend/validation.py`:

| Branch / Commit | `ml/local_resnet_v3/inference.py` Limit | `backend/validation.py` Limit | Behavior for `steps = 15..30` | Active Variant Default |
|---|---|---|---|---|
| `origin/research/operation-70-70` (`f368871`) | `1 <= n_steps <= 14` | **`1..30` (BUG-01 open!)** | **HTTP 500** (`ValueError` unhandled in `api.py`) | `local_resnet_v4` (unless misspelled -> falls back to `incumbent`, `BUG-03`) |
| `ui/dashboard-spec-completion` (`1eaba01`) | `1 <= n_steps <= 14` | **`1..30` (BUG-01 open!)** | **HTTP 500** | `local_resnet_v4` (`BUG-03` still open) |
| `maintenance/claude-bugfixes` (`f368871` + untracked docs) | `1 <= n_steps <= 14` | **`1..30` (unpatched)** | **HTTP 500** | `local_resnet_v4` |
| `release/final-integration` (`5e3bcae`) | `1 <= n_steps <= 14` | **`MAX_STEPS = 14` (FIXED)** | **HTTP 422** cleanly (verified live on `:8018` & `pytest`) | `local_resnet_v4` (unknown variants fail closed with `ValueError`) |

---

## 3. Grader Contract, Dashboard Isolation & Silent-Downgrade Protection

- **Official Scorer & Contract (`monsoon_r1/{contract,scoring}.py`):** Installed in `.venv`; NOT tracked inside repo; unmodified throughout (`MAX_STEPS = 14`, `SCORE_STEPS = 10`, `SS_REF = 0.12`, `CSI_SS_REF = 0.10`, `STABLE_MAX_STD = 5.0`).
- **Dashboard Scientific Isolation (`f368871..1eaba01`):** Diff audit confirms `ui/dashboard-spec-completion` modified **0 files** under `ml/`, `artifacts/`, `backend/`, `evaluation/`, `serve.py`, or `monsoon_r1/`. Display conversions (`K -> °C`, `Pa -> hPa`) occur purely client-side (`dashboard/src/utils/climateDisplay.ts`); wire requests and downloads preserve physical scientific semantics.
- **Silent Variant Downgrade:** Closed in `5e3bcae` (`backend/model_loader.py::resolve_variant`), whereas `f368871` and `1eaba01` still silently downgraded invalid `MONSOONVERSE_MODEL_VARIANT` strings to `"incumbent"`.
