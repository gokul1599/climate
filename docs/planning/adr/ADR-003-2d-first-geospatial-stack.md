# ADR-003: 2D-First Geospatial Architecture (MapLibre GL JS Migration Path & Permanent 3D Removal from Core Workflows)

- **Status:** Proposed (Incremental Phase 1 -> Phase 5 Upgrade)
- **Date:** 2026-11-28
- **Related Files:** `dashboard/src/components/ForecastMap.tsx`, `dashboard/src/utils/indiaGeo.ts`, `dashboard/package.json`

## Context
During previous product iterations, Three.js 3D visualizations (`LivingMonsoonField3D.tsx`, `ForecastSceneHost.tsx`) were removed from `ForecastStudioPage.tsx` in favor of a clear, high-contrast 2D Lambert Conformal Conic SVG map backed by DataMeet `Admin2.shp` (`CC BY 4.0`, 28 states + 8 UTs, 32×36 simulation grid). However, `three` (`^0.187.0`) and `@types/three` still bloat `dashboard/package.json` (`2.04 MB` Vite bundle), and pure DOM SVG rendering will face frame-rate limits when rendering sub-district India polygons, basin drainage networks, Sentinel EO overlays, or thousands of CWC/OpenAQ monitoring stations.

## Decision
1. **Enforce 2D-First Design System:** Never re-introduce 3D WebGL scenes into Forecast Studio, Overview, Hazards, or Earth Twin. Deprecate and remove unreferenced `LivingMonsoonField3D.tsx`, `ForecastSceneHost.tsx`, legacy shims, and `three`/`@types/three` dependencies in Phase 1 alongside Vite code-splitting (`<500 kB` chunk budget).
2. **Keep Current 2D SVG Map for Phase 1–4 1°×1° Compatibility:** Retain `ForecastMap.tsx` + `indiaGeo.ts` (`DataMeet CC BY 4.0`) for guaranteed WCAG 2.1 AA keyboard cell inspection and zero external tile failure on offline 32×36 rollouts.
3. **Adopt `MapLibre GL JS` (+ Selective `deck.gl`) for Phase 5 Earth Twin:** Upgrade the spatial canvas to MapLibre GL JS serving `PMTiles`/MVT vector boundaries + Cloud-Optimized GeoTIFF (`COG`) raster tiles via a dedicated tile endpoint, adding `deck.gl` overlays *only* where dense particle/wind/station counts (>5k features) require WebGL batching while preserving keyboard/screen-reader table/inspector fallbacks.

## Alternatives Considered
- **SVG-Only Forever:** Insufficient for high-resolution sub-district choropleths, radar animation tiles, and 10m–250m EO layers.
- **Re-adding Three.js 3D Scenes:** Rejected by product direction (`MONSOONVERSE_MASTER_IDEA.md` §0, §5, §17) because perspective foreshortening obscures quantitative legends and degrades mobile/a11y reliability.

## Consequences
- **Positive:** Leaner Vite bundle immediately in Phase 1; smooth multi-resolution scaling in Phase 5 without sacrificing scientific legibility or offline 32×36 accuracy.
- **Negative:** Requires dual keyboard/HUD accessibility pattern once WebGL canvas layers are introduced (solved via synchronized spatial search + accessible cell/district inspector panel).
