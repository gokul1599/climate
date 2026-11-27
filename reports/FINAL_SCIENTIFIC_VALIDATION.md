# MonsoonVerse — Final Scientific & Contract Validation Report (Phase 3)

**Date:** `2026-11-27`  
**Branch:** `release/final-integration`  
**Active Default Model:** `MonsoonVerse-LocalResNet-v4` (`local_resnet_v4`, `seed=123`)

---

## 1. Official Contract Alignment (`monsoon_r1.contract` & `monsoon_r1.scoring`)

Inspected `monsoon_r1.contract` directly from the installed official package:
- **Grid:** `32 × 36` (`6.5°N..37.5°N`, `65.5°E..100.5°E`, `1° × 1°`)
- **Channels (`axis=1`):** `("t2m", "tp", "u10", "v10", "msl", "tcwv")` in exact physical units (`K`, `mm/day`, `m/s`, `m/s`, `Pa`, `kg/m²`)
- **Horizon Constants:** `T_IN = 3`, `MAX_STEPS = 14`, `SCORE_STEPS = 10`, `LEAD_DAYS = (1, 4, 8)`, `TIME_LIMIT_S = 5.0`
- **Perturbation Regions:** `BOX_BAY_OF_BENGAL = (8.0, 20.0, 82.0, 94.0)`, `BOX_ARABIAN_SEA = (8.0, 20.0, 65.0, 75.0)`
- **Health Check Contract (`monsoon_r1.client.health`):** Sends `POST /health` expecting HTTP `200` and `status == "ready"`. Both `POST /health` and `GET /health` are supported in `backend/api.py`.

### Contract Enforcement Verification
- `backend/validation.py` now enforces `MAX_STEPS = 14` (previously `30` vs inference limit `14`), matching `monsoon_r1.contract.MAX_STEPS` and `ml/local_resnet_v3/inference.py` (`HTTP 422` on out-of-range steps).
- `validate_simulate_request()` clamps float32 serialization noise on precipitation (`[-1e-3, 0.0) -> 0.0`) on a copy of `init_states` while rejecting `tp < -1e-3` (`HTTP 422`), preventing false HTTP 500 crashes inside inference.
- `validate_rollout_output()` clips `t2m` to `[233.15, 333.15] K`, enforces `tp >= 0.0 mm/day`, verifies finite float32 arrays of exact `[steps, 6, 32, 36]`, and maps internal failures to HTTP 500 `"Model produced an invalid rollout"`.
- Protected ML artifacts & official contract modules remain 100% untouched:
  - `artifacts/local_resnet_v4/model.pt`: `5773532aca4b9d59f335aa6e547f3f19ba6ff685ea028ac27f7e6d4d3edfa6f4`
  - `artifacts/local_resnet_v3/model.pt`: `9be5ff49724110b3be1483eaa130a6155dda30a96432f98bfbe1f917f62a0c3e`
  - `artifacts/model.pt`: `1eba8c5c2f09aa83f98b071872296eae94c83bf255c48216874db00eeaf1b208`

---

## 2. Promoted Model Protocol A Performance (`reports/FINAL_70_70_EVALUATION.md`)

Evaluated across `52` zero-leakage rolling windows (`2020-01-01..2021-12-31`, `13` shock windows):

| Model / Variant | RMSE (/30) | CSI (/15) | Anti-Blur (/10) | Causality (/15) | Total (/70) | `warm_ocean` | `monsoon_stall` | Mean Eval Latency |
|---|---:|---:|---:|---:|---:| :---: | :---: | ---: |
| Incumbent (`ClimResCNN`) | `13.53` | `3.51` | `10.00` | `12.84` | **`39.87`** | `11/13` | `0/13` | `41.52 ms` |
| Challenger (`LocalResNet-v3`, `s42`) | `26.65` | `15.00` | `10.00` | `12.84` | **`64.49`** | `10/13` | `1/13` | `48.58 ms` |
| **Promoted (`LocalResNet-v4`, `s123`)** | **`27.14`** | **`15.00`** | **`10.00`** | **`13.41`** | **`65.56`** | **`13/13`** | **`2/13`** | **`50.21 ms`** |

- Day-1 / Day-4 / Day-8 mean skill scores (`LocalResNet-v4`): `0.2366` / `0.0810` / `0.0081`; Heavy-Rain CSI (`>=10 mm/d`): `0.5406` / `0.3884` / `0.2890`; Day-8 spatial variance ratios `[1.0162, 1.3241, 0.9013, 0.8820, 0.9828, 0.9222]` (`>= 0.40`).
- Zero validity failures, bitwise CPU determinism (`repeat_diff = 0.0`), and no `xarray` or training modules in the serving import graph (`test_serving_import_graph_has_no_xarray_or_train` passed).
