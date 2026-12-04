# STAGE 2.1L — PR INTEGRATION STRATEGY & MIGRATION INVENTORY

**Recommended Strategy**: **Option A — One Comprehensive Initial MonsoonVerse Integration PR** (`feature/conversational-location-explorer` → `main`)

---

## 1. PR Strategy Comparison

| Criterion | Option A: Single Comprehensive PR (Recommended) | Option B: Multiple Sequential PRs | Option C: Hold |
| :--- | :--- | :--- | :--- |
| **Dependency Graph & DB/App Coupling** | Migrations `001`–`012`, backend routes/workers, frontend contracts, and frozen `.pt` artifacts land atomically in sync. | High risk of partial-merge skew between DB schema, FastAPI contracts, and React pages. | Delays scheduled ingestion unnecessarily. |
| **Git History Preservation** | Preserves all `11` existing commits (`origin/main..HEAD`) + `1` clean selective release commit with zero history rewrite. | Requires splitting/cherry-picking `11` already-integrated commits or rewriting branch history. | N/A |
| **CI & Frozen Model Artifacts** | `.github/workflows/ci.yml` verifies all `3` frozen `.pt` hashes + tests together on the PR. | Earlier sub-PRs could fail CI if tests/models expect later migrations or routes. | N/A |
| **Rollback Complexity** | Single PR revert (`git revert -m 1`) or branch protection gate; zero orphaned intermediate states on `main`. | Multi-PR rollback requires coordinated reverts across interdependent layers. | N/A |
| **Regression Risk** | **Lowest**: full `166` pytest + `69` vitest + `tsc/vite build` + Browser QA already verified on this exact combined state. | **Higher**: intermediate PR states have never been tested in isolation. | Low |

**Decision**: **Option A** is the safest and cleanest path because `origin/main` (`b423298`) is pre-platform baseline, the `11` commits on `feature/conversational-location-explorer` form one tightly coupled platform integration (`522` files: `466` Added, `53` Modified, `3` Deleted), and all technical/security/test gates pass.

---

## 2. Deleted Frontend Components Verification (`0` Stale References)
The `3` deleted legacy components (`dashboard/src/components/ImpactExplorer.tsx`, `IndiaGridMap.tsx`, `SavedSimulations.tsx`) have **zero** remaining imports, routes, dynamic imports, navigation links, or test references anywhere in `dashboard/src/`, `backend/`, or `tests/`. They were cleanly replaced by `dashboard/src/pages/ImpactExplorerPage.tsx`, `ForecastMap.tsx`, and `SavedSimulationsPage.tsx`.

---

## 3. Corrected Exact Migration Inventory (`22` Files in `db/migrations/`)
*(Corrects Stage 2.1K's "001–011 up/down" phrasing: `001`–`010` have up+down pairs = `20` files; `011` and `012` are additive up-only = `2` files; total = `22` SQL files. All `53` resulting public tables are verified present in live Neon `neondb`.)*

| Seq | Up Migration | Down Migration | Purpose & Key Objects | Risk | Applied in Neon? | Rollback Notes |
| :-: | :--- | :--- | :--- | :---: | :---: | :--- |
| `001` | `001_phase1_security_rls.sql` | `001_phase1_security_rls_down.sql` | Ownership, RLS policies on `simulation_runs`, `auth_audit_logs`, `provider_registry` | Low (additive/RLS) | Yes | Safe `DROP POLICY`/`ALTER` |
| `002` | `002_phase1_1_app_role_grants.sql` | `002_phase1_1_app_role_grants_down.sql` | Least-privilege `monsoonverse_app` grants & RLS refinement | Low | Yes | Revokes `monsoonverse_app` grants |
| `003` | `003_phase2_operational_weather_trust.sql` | `003_phase2_operational_weather_trust_down.sql` | `weather_locations`, `forecast_runs`, `forecast_points`, `weather_observations`, `weather_warnings`, `provider_health_log`, `verification_runs` | Low | Yes | Drops Phase 2 tables |
| `004` | `004_phase3_monsoon_extreme_events.sql` | `004_phase3_monsoon_extreme_events_down.sql` | `monsoon_bulletins`, `rainfall_climatology`, `rainfall_aggregates`, `atmospheric_indicators`, `hazard_events`, `hazard_event_history`, `cyclone_tracks`, `monsoon_ai_evidence_packages` | Low | Yes | Drops Phase 3 tables |
| `005` | `005_phase4_hydrology_soil_agriculture.sql` | `005_phase4_hydrology_soil_agriculture_down.sql` | `hydro_stations`, `hydro_observations`, `hydro_reservoirs`, `hydro_reservoir_observations`, `soil_moisture_samples`, `agromet_advisories`, `farmer_farm_profiles` + RLS | Low | Yes | Drops Phase 4 tables |
| `006` | `006_phase5_earth_twin_ocean_aq_nowcast_exposure.sql` | `006_phase5_earth_twin_ocean_aq_nowcast_exposure_down.sql` | `map_layer_registry`, `ocean_product_metadata`, `marine_warning_records`, `air_quality_*`, `lightning_events`, `fire_detection_events`, `exposure_*` | Low | Yes | Drops Phase 5 tables |
| `007` | `007_phase6_data_foundation_ingestion_verification.sql` | `007_phase6_data_foundation_ingestion_verification_down.sql` | `climate_provider_registry`, `historical_ingestion_jobs`, `historical_climate_series`, `verification_pair_audit` | Low | Yes | Drops Phase 6 tables |
| `008` | `008_phase7_observation_and_verification.sql` | `008_phase7_observation_and_verification_down.sql` | `observation_dataset_catalogue`, `observation_gridded_artifacts`, `verification_experiments` | Low | Yes | Drops Phase 7 tables |
| `009` | `009_phase8_forecast_archive_and_obs_harmonisation.sql` | `009_phase8_forecast_archive_and_obs_harmonisation_down.sql` | `forecast_point_series`, `forecast_ingestion_jobs`, `observation_revisions` + `ALTER weather_observations` | Low | Yes | Drops Phase 8 tables/indexes |
| `010` | `010_phase9_worker_operations.sql` | `010_phase9_worker_operations_down.sql` | `worker_locks`, `worker_heartbeats` | Low | Yes | Drops Phase 9 tables |
| `011` | `011_stage2_1d_ensemble_persistence.sql` | **None (up-only)** | Additive `ensemble_member_forecasts`, `ensemble_forecast_summaries`, `ensemble_threshold_probabilities`, `ensemble_verification_records` | Low (additive `IF NOT EXISTS`) | Yes | Intentional up-only; rollback requires manual `DROP TABLE` or Neon branch/snapshot |
| `012` | `012_stage2_2b_climatology_pipeline.sql` | **None (up-only)** | Additive `historical_chunk_manifest`, `historical_monthly_aggregates`, `historical_climatology_normals` | Low (additive `IF NOT EXISTS`) | Yes | Intentional up-only; rollback requires manual `DROP TABLE` or Neon branch/snapshot |
