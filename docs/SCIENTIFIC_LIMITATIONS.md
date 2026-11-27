# MONSOONVERSE — SCIENTIFIC LIMITATIONS & CAUSALITY ANALYSIS

## 1. Purpose & Non-Operational Scope
MonsoonVerse (`MonsoonVerse-LocalResNet-v4` promoted default, `MonsoonVerse-LocalResNet-v3` challenger, and `MonsoonVerse-ClimResCNN` preserved incumbent) is an exploratory 1°×1° deterministic autoregressive climate digital twin trained on historical Copernicus ERA5 reanalysis (`india_climate_train.nc`, 2005–2021). It is **not** an operational weather forecasting or early-warning disaster service.

## 2. Deterministic Point Output vs Uncertainty
- `MonsoonResNet` (`local_resnet_v4`, `local_resnet_v3`) and `MonsoonResCNN` (`incumbent`) produce **single deterministic trajectories** (`model.eval()`, `torch.inference_mode()`).
- Neither emits calibrated multi-member ensemble probability distributions. Displayed uncertainty intervals (`p05`–`p95`, MAE, RMSE in `artifacts/local_resnet_v4/uncertainty_bands.json`, `artifacts/local_resnet_v3/uncertainty_bands.json`, and `artifacts/incumbent_uncertainty_bands.json`) are **historical out-of-sample validation residual quantiles**, not forecast-specific calibrated probabilities.
- Forecast skill decreases with lead time; by Day 8, deterministic `t2m` (`-0.0307`) and `tp` (`-0.0095`) on `LocalResNet-v4` slightly trail 15-day smoothed climatology on anomaly RMSE while positive skill remains on `msl` (`+0.0472`), `tcwv` (`+0.0237`), and `u10` (`+0.0193`) (overall mean skill score `+0.1086`, heavy-rain CSI Day 8 `0.2890`, Anti-Blur `10.00/10`).
- Re-training with MSE/Huber loss beyond `LocalResNet-v4`'s balanced weighting induces double-penalty variance collapse at Day 8 (threatening the `< 0.40` Anti-Blur threshold) without resolving multi-day synoptic phase uncertainty using only 6 surface ERA5 variables.

## 3. Perturbation Causality & `monsoon_stall` Analysis (`LocalResNet-v4`)
Under `monsoon_r1.scoring.causality_checks`:
- **`warm_ocean`** (`+2σ` thermal/moisture perturbation over the Bay of Bengal `[8°–20°N, 82°–94°E]`): `LocalResNet-v4` (`seed=123`) achieves **`13/13` (`100%`)** outward propagation across all 2020–2021 test windows while preserving near-zero far-field teleportation and full safety checks (`max std = 3.41 <= 5.0`).
- **`monsoon_stall`** (`-40%` `u10, v10` deceleration inside the Arabian Sea box `[8°–20°N, 65°–75°E]`): `LocalResNet-v4` improves Protocol A pass rate from **`0/13` (`ClimResCNN`) -> `1/13` (`LocalResNet-v3`) -> `2/13` (`LocalResNet-v4`)**, raising Causality score to `13.41 / 15.00`.
- **Physical Root Cause of `2/13` Ceiling:**
  1. Outside the June–September monsoon (`DJF`, `MAM`, `OND`), background tropospheric stability over the Arabian Sea suppresses deep moist convection, so slowing horizontal wind produces minimal outside-box dynamical response (`late_out ~ 0.06–0.45`, well below both `1.5 * out_0` and `0.02 * max_tot`).
  2. Even during JJAS peaks (`2020-06-19`, `2021-07-16`), `late_out` exceeds `1.5 * out_0` (`2.91 > 1.85` and `4.43 > 3.29`) yet sits slightly below the `0.02 * max_tot` amplitude floor (`4.14` and `5.29`) because a pure 40% interior wind shock concentrates initial kinetic energy (`tot_e`) inside the box while natural synoptic ERA5 damping (`r(4) ~ 0.21` for `u10`, `0.11` for `v10`) decays eddy energy over Days 4–8.
  3. An explicit synthetic Lyapunov hinge experiment (`inner_e3_lyapunov_ft`) forced higher random wind-patch growth but collapsed inner RMSE skill (`10.55 -> 3.53`) and CSI (`9.57 -> 7.34`), confirming it as a rejected trade-off.
  4. Counterfactual perturbations (`warm_ocean`, `monsoon_stall`, custom JSON shocks) measure deterministic model response to initial-state anomalies rather than causal physical attribution.

## 4. Heat-Stress Proxy & Derived Indicator Disclaimer
The Regional Monsoon Stress Explorer computes apparent temperature as `T_c + 0.33*(0.65*tcwv) - 0.70*|V| - 4.0`. This is an **unvalidated model-derived comparative proxy** (`Unvalidated Proxy` badge in UI), never a clinical, occupational, or statutory heat-stress warning.
