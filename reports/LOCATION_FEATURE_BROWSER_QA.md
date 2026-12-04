# MonsoonVerse — Location Explorer Browser & Accessibility QA

**Harness:** Headless Google Chrome via Playwright (`verify_location_feature.mjs` + `verify_upgrades.mjs` + `verify_spec_completion.mjs` + `run_browser_qa.mjs`) against live `serve.py` (`:8000`) and Vite (`:5173`).

---

## 1. Dedicated Location Explorer End-to-End & WCAG Results (`verify_location_feature.mjs`)

| Assertion | Observed Value | Status |
|---|---|---|
| Console / Page / Failed HTTP Requests | `[]` / `[]` / `[]` | **PASS** |
| Extra `/simulate` API calls during location queries | **`0`** (`2` initial load runs reused across all queries) | **PASS** |
| Example A Vizag (`Reference Context`) + Bengaluru (`Your Location`) | `vizagReferenceOk: true`, `blrUserOk: true` (`°C`, `mm/d`, `m/s`, `hPa`, `kg/m²`) | **PASS** |
| Map marker click -> `GridCellInspector` city badge sync | `inspectorCityBadgeOk: true` (`Bengaluru (Karnataka)`) | **PASS** |
| Forecast day advance (`Next day` ×4) synchronized update | `day5SyncOk: true` | **PASS** |
| Example D (3 cities), Example E (ambiguous), Example F (unknown), Example G (`needs_user_location`) | `has3Cards: true`, `ambigOk: true`, `unknownOk: true`, `needLocOk: true` | **PASS** |
| `ExportDialog` includes Queried Locations CSV button | `exportLocVisible: true` | **PASS** |
| `@axe-core/playwright` WCAG 2 A/AA audit (with multi-city comparison, chart, markers, inspector) | **`0` violations** (`axeViolations: 0`) | **PASS** |
| Responsive overflow (`desktop` 1440×900, `tablet` 768×1024, `mobile` 390×844) | `0 px` / `0 px` / `0 px` | **PASS** |
