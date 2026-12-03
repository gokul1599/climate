# ADR-004: Typed Provider-Adapter Abstraction, Temporal-Class Governance & Fallback Integrity

- **Status:** Proposed (Phase 1 Foundation & All Subsequent Integrations)
- **Date:** 2026-11-28
- **Related Files:** `dashboard/src/utils/rollingTimeline.ts`, `dashboard/src/types/climate.ts`, `backend/api.py`

## Context
Right now MonsoonVerse supports only bundled historical ERA5 simulation windows (`sample_windows.npz`), with `rollingTimeline.ts` anchoring Day 1–Day 10 labels to today's local date while keeping historical simulation caveats explicit in UI copy. Expanding to 10+ heterogeneous providers (`IMD`, `CWC`, `CPCB`, `ECMWF`, `NOAA GFS`, `Copernicus CDS/CDSE/CMEMS`, `NASA POWER/FIRMS`, `OpenAQ`) without strict internal contracts would couple UI components directly to vendor schemas and risk conflating reanalysis, live station observations, NWP forecasts, climate projections, and counterfactual model scenarios.

## Decision
1. **Strict `ProviderAdapter` Contract:** Every external data integration sits behind an isolated Python adapter (`discover`, `health_check`, `fetch`, `normalise`, `validate`, `persist`, `attribute`, `report_status`). No frontend component calls third-party APIs directly or parses vendor-specific JSON.
2. **Immutable Provenance & Raw+Normalised Lineage:** Persist raw responses/files alongside CF-named normalized arrays linked via `dataset_versions` (recording exact `license`, `attribution_text`, `observed_at`, `issued_at`, `valid_from`, `valid_to`, `ingested_at`).
3. **Mandatory Six-Class Temporal Taxonomy:** Every API response & UI widget tags payloads as `observation` | `reanalysis` | `forecast` | `projection` | `scenario` | `historical_replay`. UI components enforce distinct badges and prevent rolling calendar headers from altering a dataset's true `valid_from`/`valid_to`.
4. **Honest Degraded Fallback:** Outages surface provider health status visibly (`Trust Center` + global status bar); official agency warnings (`IMD`, `CWC`) are never silently replaced by uncalibrated model heuristics.

## Alternatives Considered
- **Direct Frontend/Backend Pass-Through JSON:** Rejected due to unit mismatches (`K` vs `°C`, `Pa` vs `hPa`, `kg/m²/s` vs `mm/day`), CORS/key exposure, and breaking UI changes on vendor schema drift.

## Consequences
- **Positive:** Swapping a commercial vs non-commercial provider (e.g., Open-Meteo vs ECMWF/IMD) or recovering from a paused endpoint (`SoilGrids REST`) requires touching only one adapter without UI rewrites.
- **Negative:** Higher upfront schema discipline and ingestion storage for raw audit preservation.
