# MonsoonVerse — India Map Geographic Accuracy & Cartographic Reconstruction Report

**Active Branch:** `feature/conversational-location-explorer` (branched from `release/final-integration`)  
**Protected Model Checkpoint:** `artifacts/local_resnet_v4/model.pt` (`MonsoonVerse-LocalResNet-v4`)  
**Protected Checkpoint SHA-256:** `5773532ACA4B9D59F335AA6E547F3F19BA6FF685EA028AC27F7E6D4D3EDFA6F4` (verified unchanged)

---

## 1. Root Cause of Previous Map Inaccuracies

Auditing the prior implementation ([ForecastMap.tsx](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/dashboard/src/components/ForecastMap.tsx) and [LivingMonsoonField3D.tsx](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/dashboard/src/components/LivingMonsoonField3D.tsx)) identified six direct causes of inaccuracy:

1. **Hand-authored sparse polyline outlines:** India and Sri Lanka were drawn using hardcoded 23-point (`INDIA_COAST_REF`), 17-point (`INDIA_NORTH_REF`), and 6-point (`SRI_LANKA_REF`) coordinate approximations that flattened the Rann/Gulf of Kutch, Gulf of Khambhat, Gulf of Mannar, Siliguri corridor, Northeast border indentations, and northern Ladakh/Jammu & Kashmir geometry.
2. **Missing administrative structure:** Zero state or Union Territory polygons or shared internal borders existed anywhere in the UI.
3. **Missing island territories:** Neither Lakshadweep nor the Andaman & Nicobar Islands existed in the prior outline geometry.
4. **Planar Equirectangular aspect-ratio stretching:** The 32×36 grid used CSS Grid `aspect-square` cells (`1° lon = 1° lat` planar spacing on a `360×320` viewBox), stretching northern latitudes (~30°–37°N) horizontally by ~18–22% relative to N–S scale.
5. **Snapped city marker placement:** City pins were previously plotted at the snapped `1°×1°` grid center (`cellLat, cellLon`) rather than their true WGS84 geographic position (`requestedLat, requestedLon`).
6. **Blurred national vs simulation domain distinction:** All `32 × 36` cells filled an unmarked rectangle with no domain footprint boundary differentiating Indian land territory from maritime or external domain cells.

---

## 2. Geographic Datasets Selected & Provenance Audit

### Audit of Initial Source (`udit-001/india-maps-data@2884453`)

A release-gate audit of `https://github.com/udit-001/india-maps-data` (`@2884453` manifest and `README.md`) established that:
1. No `LICENSE`, `LICENSE.md`, or `LICENSE.txt` file is present anywhere in that repository.
2. Its `README.md` explicitly states that the files were `"curated from publicly available sources on the internet for personal usage"`.
3. Clear public/open redistribution rights for a public GitHub repository could therefore not be established from `udit-001/india-maps-data`.

### Replacement Open-Licensed Source (`datameet/maps`)

We replaced the boundary dataset completely with the upstream open-licensed DataMeet India shapefile:

- **India States & Union Territories (`indiaStatesTopo.json`, `758,470` bytes):**
  - Converted directly from `datameet/maps` (`States/Admin2.shp`, `States/Admin2.dbf`, `States/Admin2.prj` — `GCS_WGS_1984` / EPSG:4326), containing all post-2019 **28 States + 8 Union Territories** (`36` entities total, including Ladakh with official code `38`, Jammu & Kashmir `01`, merged Dadra & Nagar Haveli and Daman & Diu `26`, Telangana `36`, and all 8 Northeastern states).
  - Preserves DataMeet's documented Survey-of-India-matched external bounds (`68.095°–97.4125°E, 6.755°–37.0775°N`) across `13,590` junction-preserving quantized arcs (`0.0025°` grid) with exact exterior clockwise (`signed_area < 0`) and enclosed enclave hole (`signed_area > 0`) winding validated by `d3-geo` (`0` inverted polygons across all `36` entities; e.g., Gujarat enclaves & Tamil Nadu Puducherry enclaves verified).
  - Full archipelago geometry retained: **Lakshadweep** (`21` atoll polygons spanning `72.165°–73.703°E, 8.265°–11.705°N`) and **Andaman & Nicobar Islands** (`182` island polygons spanning `92.205°–93.942°E, 6.755°–13.673°N`), actually `128 KB` smaller raw (`~186 KB` gzipped) than `udit-001/india_topo.json` (`886,611` bytes) while retaining higher coastal & island fidelity.
- **Regional Island Context (`sriLankaContext.json`, `1,164` bytes):**
  - Sri Lanka polygon extracted from Natural Earth 1:50m (`world-atlas@2/countries-50m.json`).

---

## 3. Source URLs, Versions, and Licenses

- **India States & Union Territories:** DataMeet India Community Maps (`https://github.com/datameet/maps`, `States/Admin2.shp` / `Admin2.dbf` / `Admin2.prj`) — **Creative Commons Attribution 4.0 International (CC BY 4.0)**, attribution: `"India State and Union Territory boundaries by DataMeet India community (CC BY 4.0)"` (recorded in `INDIA_GEO_ATTRIBUTION` in [indiaGeo.ts](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/dashboard/src/utils/indiaGeo.ts) and displayed in the [ForecastMap.tsx](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/dashboard/src/components/ForecastMap.tsx) map footer).
- **Sri Lanka Context Outline:** Natural Earth 1:50m via `world-atlas@2` (`https://cdn.jsdelivr.net/npm/world-atlas@2/countries-50m.json`) — **Public Domain (CC0 / Natural Earth Terms)**.
- **Projection & Topology Libraries:** `d3-geo@3.1.2` (ISC) and `topojson-client` (ISC).

---

## 4. Projection Selected & Geometric Rationale

- **Projection:** **Lambert Conformal Conic (`geoConicConformal`)** configured for Survey of India / regional meteorological convention (`parallels([12, 30])`, `rotate([-82.5, 0])`, fitted into locked SVG `viewBox="0 0 740 650"` with `preserveAspectRatio="xMidYMid meet"`).
- **Why:**
  - Conformal conic preserves local coastal and state shapes across the 6°N–38°N latitudinal span and converges meridians accurately northward (verified by test: longitudinal pixel width at `35°N` is strictly narrower than at `10°N`).
  - Eliminates high-latitude horizontal E–W stretching compared to equirectangular (`1:1` pixel-per-degree).
  - Measured live SVG aspect ratio in headless Chromium matches `740 / 650 = 1.13846` (`738.66 × 648.81`, ratio `1.13847`).
- **Island Insets:** Two local-scale LCC projections (`LAKSHADWEEP_PROJECTION` over `71.5°–74.2°E, 7.8°–12.2°N`; `ANDAMAN_PROJECTION` over `91.6°–94.5°E, 6.3°–14.0°N`) render side-by-side island inset panels below the main map so individual archipelago islands and capitals (`Kavaratti`, `Port Blair`) remain clear without overlapping coastal India or Sri Lanka.

---

## 5. Mainland, State, Union Territory & Island Coverage

- **Total Administrative Entities:** `36` (`28 States + 8 Union Territories`), zero duplicate names/codes, zero negative/inverted spherical polygon areas (`0 < geoArea < 0.15` steradians across all 36 entities).
- **Northeast India:** All 8 states (`Arunachal Pradesh`, `Assam`, `Manipur`, `Meghalaya`, `Mizoram`, `Nagaland`, `Sikkim`, `Tripura`) + narrow West Bengal Siliguri corridor rendered seamlessly via shared topological arcs without clipping.
- **Islands:** Rendered at exact `[lon, lat]` positions on the main map AND in dedicated Lakshadweep (`Kavaratti`) & Andaman & Nicobar (`Port Blair`) zoomed insets with clickable local grid cells.
- **Administrative Border Integrity:** Shared internal State borders (`topojson.mesh(topo, states, a !== b)`), distinct UT border mesh (`a !== b` touching UTs), and sovereign outer boundary (`a === b`) prevent double-stroking or polygon gaps.

---

## 6. Alignment of the 32 × 36 Climate Grid with Real Geography

Verified directly against `official-kit/release/india_climate_train.nc` via `h5netcdf` and `artifacts/local_resnet_v4/static_fields.npz`:

- **Dimensions & Ordering:** `lat: 32` ascending `6.5, 7.5, ..., 37.5°N` (S→N, Δ1.0°); `lon: 36` ascending `65.5, 66.5, ..., 100.5°E` (W→E, Δ1.0°).
- **Cell Geometry:** Each `(i, j)` cell `[lat ± 0.5°, lon ± 0.5°]` is projected directly through `INDIA_PROJECTION` as a 6-point curvilinear quadrangle following parallel curvature (`PROJECTED_GRID_CELLS`, `1,152` paths) inside the dashed `65.0°–101.0°E, 6.0°–38.0°N` `MODEL_DOMAIN_BORDER_D`.
- **No Fabrication / No Shifting:** Cells are never stretched or moved to fit state outlines; intersecting cell counts per State/UT (`coveringTotalCells`, `coveringLandCells`) are reported honestly at native 1°×1° resolution, and out-of-domain queries cleanly return `Outside Model Domain`.

---

## 7. Application of Land-Sea Mask (`LAND_SEA_MASK`) & Orography

- `LAND_SEA_MASK` (`[32][36]`, range `[0.0, 1.0]`) and `OROGRAPHY_M` (`[32][36]`) align identically with `(lat[i], lon[j])`: verified inland cell `(23.5°N, 78.5°E)` lies inside Madhya Pradesh with `LSM > 0.95`, Himalayan cell `(34.5°N, 77.5°E)` lies inside Ladakh UT with `OROGRAPHY_M > 3,000 m`, coastal/island Sri Lanka rows match Natural Earth coastline, and open Arabian Sea cell `(12.5°N, 66.5°E)` lies outside Indian territory with `LSM = 0.0`.
- Hover tooltips report exact `LSM %`, `Orography (m)`, `Row/Col`, `(lat, lon)`, State/UT or maritime classification, `unit`, `dayLabel`, and `modelName`.

---

## 8. City Position Validation Results

All 14 target validation cities across mainland India, Himalayas, Northeast, and both island groups were verified in [indiaGeo.test.ts](file:///C:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/dashboard/src/__tests__/indiaGeo.test.ts) and live headless Chromium (`verify_india_cartography.mjs`):

| City | State / UT Verified (`geoContains`) | Coordinates Validated | Grid Cell Mapped & Pinned |
|---|---|---|---|
| New Delhi | Delhi | 28.61°N, 77.21°E | Verified inside viewBox & Delhi UT |
| Mumbai | Maharashtra | 19.08°N, 72.88°E | Verified on Konkan coast + tethered cell |
| Bengaluru | Karnataka | 12.97°N, 77.59°E | Verified + clickable pin |
| Chennai | Tamil Nadu | 13.08°N, 80.27°E | Verified on Coromandel coast |
| Hyderabad | Telangana | 17.39°N, 78.49°E | Verified |
| Kolkata | West Bengal | 22.57°N, 88.36°E | Verified |
| Visakhapatnam | Andhra Pradesh | 17.69°N, 83.22°E | Verified |
| Thiruvananthapuram | Kerala | 8.52°N, 76.94°E | Verified |
| Jaipur | Rajasthan | 26.91°N, 75.79°E | Verified |
| Lucknow | Uttar Pradesh | 26.85°N, 80.95°E | Verified |
| Guwahati | Assam | 26.14°N, 91.74°E | Verified in NE corridor |
| Srinagar | Jammu and Kashmir | 34.08°N, 74.80°E | Verified in northern J&K |
| Port Blair | Andaman and Nicobar Islands | 11.62°N, 92.73°E | Verified on main map + A&N inset |
| Kavaratti | Lakshadweep | 10.57°N, 72.64°E | Verified on main map + Lakshadweep inset |

---

## 9. Interactive Features Implemented

- **Navigation:** Zoom In, Zoom Out, Focus Mainland India (`1.2×`), Reset / Fit Model Domain (`65°–101°E, 6°–38°N`), drag-to-pan pointer handler + keyboard directional pan buttons, and Fullscreen toggle.
- **Layer Toggles:** `India Outline`, `States (28)`, `UTs (8)`, `1° Grid`, `Graticule`, `Island Insets`.
- **State/UT Inspection:** Inverse-projected hover boundary detection (`INDIA_PROJECTION.invert`) with restrained Electric Lime `#C7F36B` outline, State/UT dropdown filter + Lock button, and honest `1°×1°` overlapping cell dimming.
- **Synchronized Overlays:** Curvilinear `regionBox` and `scenarioBox` boundaries, projected `u10/v10` wind vectors, keyboard-accessible (`Enter`/`Space`) cell selection synced with `GridCellInspector`, and `LivingMonsoonField3D` upgraded to share `INDIA_3D_OUTER_RINGS` / `INDIA_3D_STATE_RINGS` / `SRI_LANKA_3D_RINGS` + true `requestedLat`/`requestedLon` pin coordinates.

---

## 10. Files Created and Changed (Cartographic Reconstruction Scope)

- **Created:**
  - `dashboard/src/data/indiaStatesTopo.json`
  - `dashboard/src/data/sriLankaContext.json`
  - `dashboard/src/utils/indiaGeo.ts`
  - `dashboard/src/__tests__/indiaGeo.test.ts`
  - `reports/INDIA_CARTOGRAPHIC_RECONSTRUCTION_REPORT.md`
  - `reports/india_cartography_browser_verify.json`
- **Modified:**
  - `dashboard/package.json` & `dashboard/package-lock.json` (added `d3-geo`, `topojson-client`, `@types/d3-geo`, `@types/topojson-client`)
  - `dashboard/src/types/climate.ts` (added optional `requestedLat`/`requestedLon` on `LocationMapMarker`)
  - `dashboard/src/App.tsx` (passed real `requestedLat`/`requestedLon` into `locationMarkers`)
  - `dashboard/src/data/indianLocations.ts` (added UT capitals `Kavaratti` and `Daman`)
  - `dashboard/src/components/ForecastMap.tsx` (complete LCC SVG cartographic reconstruction + layer controls + State/UT hover/select + island insets)
  - `dashboard/src/components/LivingMonsoonField3D.tsx` (digitized TopoJSON borders + Sri Lanka context + exact WGS84 pin coords)

---

## 11. Test Commands & Observed Results (All Executed Post-Final-Edit)

- **TypeScript:** `cd dashboard && npx tsc --noEmit` -> **0 errors**.
- **Frontend Unit & Geospatial Tests:** `cd dashboard && npm test` -> **6 files, 33/33 tests passed** (includes `indiaGeo.test.ts` 5/5 verifying `36` entities, `0 < geoArea < 0.15`, `datameet/maps` `CC BY 4.0` attribution, and all 14 validation cities + islands).
- **Production Bundle:** `cd dashboard && npm run build` -> **passed in 13.28s** (`LivingMonsoonField3D` 143.11 kB gzipped).
- **Backend & Official Contract Validation:** `python -m pytest tests -q` -> **32 passed in 24.17s**; `python -m monsoon_r1.repo_scan .` & `python -m monsoon_r1.schema_validator http://127.0.0.1:8000` -> `RESULT: all checks passed` (`no perturbation`, `warm_ocean`, `zeros` across JSON lists & base64).
- **India Cartography Playwright Suite (`verify_india_cartography.mjs`):** `aspect_ratio_preserved: true` (`1.13847` vs `1.13846`), `island_insets_present: true`, `state_ut_selection_works: true` (Ladakh `Code 38`), `focus_india_zoom: true`, `all_6_test_cities_pinned: true`, `city_true_coords_verified: true`, 0 console/page/request errors; all responsive viewports (`1920×1080`, `1440×900`, `1024×768`, `768×1024`, `390×844`) reported `overflow_px: 0`.
- **Accessibility & Full Dashboard Release Gate (`verify_release_gate.mjs`, `verify_upgrades.mjs`):**
  - **Root cause & fix for intermittent `Overview` transition contrast failure:** `@keyframes mvFadeSlideIn` in `dashboard/src/styles/index.css` started page transitions at `opacity: 0.01`, causing `axe-core` to sample dim composited `#0a0d0b` over `#080b0a` (`1.01:1` contrast) immediately after switching routes (`Overview -> Scenario Lab -> warm_ocean -> Overview`). Fixed cleanly by animating pure `transform: translateY(5px)` -> `translateY(0)` at constant `opacity: 1`.
  - **Keyboard Modal Accessibility Fix:** Added a `window` `Escape` key listener in `dashboard/src/components/ExportDialog.tsx` so modal close via `Escape` works regardless of internal trigger focus (`saveModalEscapeOk: true`).
  - **WCAG 2.1 A/AA `axe-core` Audit:** **0 violations (0 critical/serious)** on initial `Overview` loading state, immediately after `Scenario Lab -> warm_ocean -> Overview` transition (`0ms`), and across all **9/9 settled pages**.
  - **Responsive Viewport Matrix:** **0/63 overflow (`7 viewports × 9 pages`)**, Settings reload persistence verified, `0` console/page/unexpected HTTP errors.
  - **Live Neon DB Note:** Local OS DNS on this workstation currently fails to resolve `ep-proud-sun-biqngtnp-pooler.c-5.ap-southeast-1.aws.neon.tech` (`[Errno 11001] getaddrinfo failed`), so live Neon CRUD UI (`run_browser_qa.mjs` Stage D) stayed cleanly disabled (`Neon DB · error`, offline-safe UI degradation confirmed; dormant DB unit behavior verified in `pytest tests -q`).

---

## 12. Multi-Viewport Visual Screenshots Captured & Inspected

Captured in `C:\Users\gokul\.gemini\antigravity\brain\bbfdc898-98bc-4568-bc9c-1daa57699f66\scratch\india_map_qa\`:
- `desktop_large_1920x1080_overview.png`
- `laptop_1440x900_overview.png`
- `laptop_1440x900_forecast_2d_states.png`
- `scenario_lab_comparison_1440x900.png`
- `tablet_landscape_1024x768_overview.png`
- `tablet_portrait_768x1024_overview.png`
- `mobile_portrait_390x844_overview.png`

---

## 13. Remaining Data Limitations

- **Simulation Grid Resolution (1°×1°):** MonsoonVerse outputs live predictions on a coarse ~111 km rectilinear grid (`6.5°–37.5°N, 65.5°–100.5°E`). Small states/UTs (e.g., `Delhi`, `Chandigarh`, `Goa`, `Puducherry`, `DNH & DD`, `Lakshadweep`) intersect only 1–2 grid cells; highlighting states or pinning cities never fabricates sub-grid local weather values.
- **Boundary Simplification Precision:** `indiaStatesTopo.json` quantizes DataMeet `Admin2.shp` coordinates onto a `0.0025°` (~275 m) grid with junction-preserving Douglas-Peucker arc simplification (`eps = 0.9–1.6` grid units) while retaining all 21 Lakshadweep atolls and 182 Andaman & Nicobar polygons.

---

## 14. Protected Model Integrity Confirmation

Verified via `Get-FileHash -Algorithm SHA256 artifacts\local_resnet_v4\model.pt`:
- **SHA-256:** `5773532ACA4B9D59F335AA6E547F3F19BA6FF685EA028AC27F7E6D4D3EDFA6F4` (exact match; `ml/`, checkpoints, scorer, R1 API contracts, and inference outputs untouched).
