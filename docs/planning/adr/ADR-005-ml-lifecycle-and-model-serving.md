# ADR-005: ML Model Lifecycle Preservation (`LocalResNet-v4`), Serving Isolation & Verification Gatekeeper

- **Status:** Proposed (Preserved Immediately; Expanded Phase 2–6)
- **Date:** 2026-11-28
- **Related Files:** `backend/model_loader.py`, `ml/local_resnet_v3/{model.py,inference.py}`, `artifacts/local_resnet_v4/manifest.json`, `evaluation/ten_day_eval.py`

## Context
`MonsoonVerse-LocalResNet-v4` (`seed=123`, `313,030` parameters, `dilations=[1,2,4,1]`, SHA-256 `5773532aca4b9d59f335aa6e547f3f19ba6ff685ea028ac27f7e6d4d3edfa6f4`) achieved `65.56/70` on zero-leakage Protocol A (`2005–2019 -> 2020–2021`), alongside preserved `LocalResNet-v3` (`64.49/70`) and incumbent `ClimResCNN` (`39.87/70`). Meanwhile, raw `india_climate_train.nc` is absent from the local git worktree, `LocalResNet-v4` outputs deterministic trajectories with empirical residual intervals (not calibrated probabilities), and `monsoon_stall` (`2/13`) remains bounded by 6-surface-variable input physics.

## Decision
1. **Immutable Benchmark Registry:** Freeze `LocalResNet-v4` (`5773532a...`), `LocalResNet-v3` (`9be5ff49...`), and `ClimResCNN` (`1eba8c5c...`) in `model_versions` as read-only benchmarks. Never retrain over existing checkpoints or alter R1 `/simulate` input/output contracts.
2. **Threadpool / Dedicated Model Serving:** Move synchronous `predict_rollout` off the FastAPI asyncio event loop immediately (`run_in_threadpool`), reserving dedicated GPU/CPU inference workers for any future ensemble/multi-level models.
3. **Mandatory Promotion Gates (ECC `mle-workflow` + Trust Center):** Any candidate ML model (ensemble, statistical post-processing, downscaling, or upper-air model) requires: time-separated zero-leakage splits, reproducible dataset manifest, comparison against operational NWP (`IMD`/`ECMWF`/`GFS`) + persistence + climatology, calibration/Brier verification for probabilities, failure-mode notes, and one-click rollback.
4. **Honest Scope Boundary:** Continue surfacing `LocalResNet-v4` strictly as a deterministic **Historical Replay / Counterfactual Scenario** engine rather than an operational live weather forecaster.

## Alternatives Considered
- **Retraining `LocalResNet-v4` In-Place or Promoting Heuristic Post-Hoc Fixes:** Rejected because overwriting breaks baseline scientific comparability and violates Section 4 preservation mandates.

## Consequences
- **Positive:** Preserves validated benchmark score & reproducibility while enabling disciplined scientific improvements (upper-air pressure predictors, ensemble calibration, live NWP blending).
- **Negative:** Requires external data re-attachment (`india_climate_train.nc` / fresh ERA5 extracts) before executing new ML training cycles.
