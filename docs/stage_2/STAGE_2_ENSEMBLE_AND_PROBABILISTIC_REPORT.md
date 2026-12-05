# STAGE 2 ENSEMBLE & PROBABILISTIC FORECASTING REPORT (`S2-02`)

## 1. Ensemble Processing Foundation
- Source: ECMWF IFS `enfo` (`type=ef`/`pf`, `50` perturbed members at `0.25 deg`, decoded via `ecCodes`).
- Statistics (`backend/ensemble_engine.py`): Sample standard deviation (`ddof=1`), mean, median, and Hyndman & Fan Type 7 quantiles (`p10`, `p25`, `p50`, `p75`, `p90`), tracking `member_count_valid` and `missing_member_count` without masking incomplete ensembles.

## 2. Threshold Probabilities & Zero-Inflated Precipitation
- `compute_custom_threshold_probabilities` (`backend/calibration_engine.py`) computes:
  - 50% IQR (`[p25, p75]`) and 80% central (`[p10, p90]`) prediction intervals.
  - Custom exceedance (`>= T`) and below-threshold (`<= T`) frequencies.
  - Zero-inflated precipitation metrics (`measurable_precip_prob_gt_0_1mm`, `dry_member_fraction`).
- Reliability guard: All unverified ensemble outputs carry `calibration_status: "RAW_ENSEMBLE_FREQUENCY_UNVERIFIED"`.

## 3. Operational Limitations
- Live `ecmwf-ifs-ens` ingestion in GitHub Actions (`47501363715`, `47504768863`) exceeded its 180.0s subprocess deadline when retrieving 3×50-member slices (`step=24`, `step=3`, `step=27`).
- Live ensemble accumulation is currently blocked by Neon PostgreSQL quota exhaustion and Neon S3 throttling.
