# PHASE 3 — SCIENTIFIC VALIDATION REPORT

**Date:** 2026-11-28

## Scientific Governance & Non-Fabrication Verification
1. **Official vs. Experimental Separation:** Enforced in `HazardEventRecord._validate_official_flag` (`is_official=True` requires `classification == OFFICIAL_SOURCE`). All model-derived 24h rainfall signals are tagged `EXPERIMENTAL_RISK` with explicit disclaimer.
2. **No Synthetic Onset/Withdrawal:** `build_unconfigured_imd_onset_withdrawal_bulletins()` returns `NOT_CONFIGURED` / `INSUFFICIENT_DATA` with `effective_date=None`.
3. **No Fabricated IVT:** `compute_ivt_from_pressure_levels()` refuses surface-only inputs (`len(sorted_levels) < 3`) and returns `INSUFFICIENT_DATA`. Surface humidity (`q_2m`) is explicitly labeled as a surface proxy only.
4. **No Fabricated Anomalies or SPI:** Both `compute_rainfall_anomaly` (`sample_years >= 10`) and `compute_spi_gamma` (`sample_years >= 30`) enforce minimum historical sample gates and return `INSUFFICIENT_DATA` otherwise.
5. **Phase 2 Trust Gate Preserved:** Live verification remains `0 / 20` matched pairs (`INSUFFICIENT_VERIFICATION_DATA`); no synthetic accuracy metrics are displayed.
