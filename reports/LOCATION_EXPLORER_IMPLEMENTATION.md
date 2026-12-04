# MonsoonVerse — Conversational Location Explorer Implementation Report

**Branch:** `feature/conversational-location-explorer` (created from `release/final-integration` @ `5e3bcae`)  
**Protected Model:** `MonsoonVerse-LocalResNet-v4` (`artifacts/local_resnet_v4/model.pt`, SHA-256 `5773532aca4b9d59f335aa6e547f3f19ba6ff685ea028ac27f7e6d4d3edfa6f4`, **UNMODIFIED**)

---

## 1. Architecture & Components Added / Updated

| File | Purpose | Offline & Contract Compliance |
|---|---|---|
| `dashboard/src/data/gridMetadata.ts` | Exact `32 × 36` `DATASET_LAT`, `DATASET_LON`, `LAND_SEA_MASK`, and `OROGRAPHY_M` extracted directly from `artifacts/local_resnet_v4/static_fields.npz` and `monsoon_r1.contract`. | Zero invented coordinates; 100% dataset-faithful. |
| `dashboard/src/data/indianLocations.ts` | Offline database of `69` Indian cities, capitals, key districts, abbreviations (`vizag`, `blr`, `hyd`, `bza`), historical/alternate names (`calcutta`, `madras`, `trivandrum`), and Telugu variants (`విశాఖపట్నం`, `బెంగళూరు`, `హైదరాబాద్`, `విజయవాడ`, `వరంగల్`). | Zero network calls, zero GPS, zero external geocoding. |
| `dashboard/src/utils/locationParser.ts` | Deterministic NLP & role classifier (`user`, `reference`, `compare`, `inspect`), Telugu suffix stripping, Damerau-Levenshtein spelling recovery, decimal coordinate parser, live-weather / historical-context detection, and ambiguity/unknown clarification triggers. | Pure TypeScript, zero external LLM/NLP libs. |
| `dashboard/src/utils/locationGridMapper.ts` | Memoized Haversine coordinate-to-grid mapper (`>= 0.20` coastal / `>= 0.50` land threshold, `<= 180 km` nearshore land adjustment, shared-cell detection, out-of-domain guard), 6-variable simulation extractor, and mathematical multi-location comparison generator. | Reads active `normalRollout`/`perturbedRollout` only (`0` duplicate `/simulate` calls). |
| `dashboard/src/components/ConversationalWeatherExplorer.tsx` | Accessible prompt input, suggested queries, structured A–D scientific cards, polite `aria-live` announcements, `Recharts` multi-city bar comparison, Prime/Multiverse deltas, and loading/clarification/error banners. | Uses `MonsoonVerse Simulated Forecast` labeling and honest 1°×1° disclosures. |
| `dashboard/src/components/ForecastMap.tsx` & `GridCellInspector.tsx` | Added `locationMarkers` SVG rings + interactive clickable marker pills across Prime, Multiverse, and Difference maps (`Overview`, `Forecast Studio`, `Scenario Lab`) and city provenance pills inside `GridCellInspector`. | Reuses existing map and inspector cleanly. |
| `dashboard/src/pages/{ForecastStudioPage,OverviewPage,ScenarioLabPage}.tsx`, `App.tsx`, `ExportDialog.tsx`, `exporters.ts`, `types/climate.ts` | Lifted synchronized location state across `D0–D10`, Prime/Multiverse mode switching, and CSV/JSON/PDF location exports (`exportQueriedLocationsCsv`). | Official `/health` & `/simulate` APIs untouched. |
