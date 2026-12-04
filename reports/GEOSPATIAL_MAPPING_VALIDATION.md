# MonsoonVerse — Geospatial Coordinate-to-Grid Mapping Validation

**Authority Metadata:** `artifacts/local_resnet_v4/static_fields.npz` (`channels = ['land_sea_mask', 'orography_m']`, shape `(2, 32, 36)`) & `monsoon_r1.contract` (`LAT = 6.5..37.5°N`, `LON = 65.5..100.5°E`) exported verbatim to `dashboard/src/data/gridMetadata.ts`.

---

## 1. Land-Sea Mask Calibration & Mapping Strategy

Direct inspection of `static_fields.npz` established that major Indian coastal cities lie on mixed 1°×1° land/sea cells:
- `Visakhapatnam` (`17.69°N, 83.22°E`): cell `(11, 18)` (`17.5°N, 83.5°E`), `lsm = 0.304`, `orog = 97.0 m` (`Coastal Grid`)
- `Chennai` (`13.08°N, 80.27°E`): cell `(7, 15)` (`13.5°N, 80.5°E`), `lsm = 0.357`, `orog = 25.1 m` (`Coastal Grid`)
- `Mumbai` (`19.08°N, 72.88°E`): cell `(13, 7)` (`19.5°N, 72.5°E`), `lsm = 0.343`, `orog = 63.2 m` (`Coastal Grid`)
- `Bengaluru` (`12.97°N, 77.59°E`): cell `(6, 12)` (`12.5°N, 77.5°E`), `lsm = 0.989`, `orog = 712.8 m` (`High`)
- `Hyderabad` (`17.39°N, 78.49°E`): cell `(11, 13)` (`17.5°N, 78.5°E`), `lsm = 0.988`, `orog = 450.2 m` (`High`)

**Strategy Implemented (`locationGridMapper.ts`):**
1. **Domain Guard:** Rejects coordinates outside `[6.0..38.0°N, 65.0..101.0°E]` (`Outside Model Domain`) without clamping silently to border cells, and suggests the closest supported city.
2. **Haversine Selection + Water Avoidance:** Selects nearest cell center; if `lsm < 0.20` (water-dominated cell), searches within `180 km` for the nearest valid land/coastal cell (`lsm >= 0.20`, preferring `lsm >= 0.50`) and labels `usedNearestLandFallback = true` (`Coastal Adjusted`). Deep offshore/island cells without mainland neighbors within `180 km` (e.g., Port Blair `lsm = 0.058`) are transparently labeled `Maritime Cell`.
3. **Shared-Cell Detection:** When two cities map to the same 1°×1° box (verified in test: `Vijayawada` & `Amaravati` -> `(10, 15)` at `16.5°N, 80.5°E`), cards explicitly display `Shares 1°×1° climate grid cell with: ...`.
4. **Approximate Resolution Honesty:** Every card states the ~1°×1° (~111 km) regional cell size and distance from requested city coordinates.
