# Phase 7 — Calibration Readiness Report

## Conditional Calibration Decision: **DEFERRED**
Per Phase 7.7 rules, calibration (bias correction or quantile mapping) must **not** be applied until sufficient independent observation-forecast pairs exist to maintain separate calibration (`>= 60` pairs) and untouched held-out verification (`>= 30` pairs) splits (`>= 90` total paired samples).

- **Current Paired Samples:** `0` (`evaluate_calibration_readiness()` returns `status = "DEFERRED"`).
- **Frozen Checkpoints:** Untouched (`artifacts/local_resnet_v4/model.pt`, `artifacts/local_resnet_v3/model.pt`, `artifacts/model.pt`).
