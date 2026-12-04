# MonsoonVerse — Full Stack & Regression Report (Location Explorer Integration)

**Branch:** `feature/conversational-location-explorer` (based cleanly on `release/final-integration` @ `5e3bcae`)  
**Protected `v4` Checkpoint SHA-256:** `5773532aca4b9d59f335aa6e547f3f19ba6ff685ea028ac27f7e6d4d3edfa6f4` (**UNMODIFIED**)

---

## 1. Regression Verification Matrix

| Suite | Scope & Command | Result |
|---|---|---|
| **TypeScript & Vite Build** | `cd dashboard && npx tsc --noEmit && npm run build` | `0` TS errors; `2,590` modules built in `13.11s` |
| **Vitest Unit & Component Suite** | `cd dashboard && npm test` | **4 / 4 files, 22 / 22 tests passed in 12.04s** (`climateDisplay`, `components`, `lifecycle`, `locationExplorer`) |
| **Python Backend & Contract Suite** | `python -m pytest tests -q` | **32 passed in 13.33s** (`0` failures, `0` skipped) |
| **Organiser Static Anti-Cheat & Health** | `python -m monsoon_r1.repo_scan .` | **Exit `0`** (`15.0 / 15.0`, `flags=[]`) |
| **Organiser Wire Validator** | `python -m monsoon_r1.schema_validator http://127.0.0.1:8000` | **`RESULT: all checks passed`** (`0.08s–0.20s`, JSON lists & base64) |
| **9-Page Upgrade Regression QA** | `node verify_upgrades.mjs` | `UP=0` (`0` errors, all 5 upgrade checks `true`) |
| **Spec Completion & 9-Page `axe-core`** | `node verify_spec_completion.mjs` | `SPEC=0` (13/13 spec checks `true`, **`0` `axe-core` violations across all 9 pages**, `0/27` overflow) |
| **7-Viewport × 9-Page Matrix + Neon CRUD + Exports** | `node run_browser_qa.mjs` | `QA=0` (`console_errs=0`, `page_errs=0`, `http_errs=0`, `overflow_cells=0/63`, `exports=7`) |
| **Location Explorer E2E & Accessibility** | `node verify_location_feature.mjs` | **Exit `0`** (`0` duplicate `/simulate` calls, `axeViolations: 0`, `0` overflow) |

---

## 2. Explicit Scope & Known Limitations
- **Approximate Spatial Scale:** MonsoonVerse operates on a `1° × 1°` (~111 km) ERA5 grid; displayed values represent regional grid-box averages rather than hyperlocal street/station readings.
- **Offline Database Boundaries:** Recognizes 69 curated Indian cities, state capitals, key districts (including Telugu/English variants) plus arbitrary decimal coordinates within `6.0..38.0°N, 65.0..101.0°E`. Smaller towns outside the bundled catalog gracefully prompt the user for a nearby city, district, or decimal coordinates.
- **Non-Observational Forecast & Historical Context:** MonsoonVerse outputs deterministic `LocalResNet-v4` simulated rollouts and treats user-mentioned past rainfall strictly as conversational context rather than verified historical observations.
- **Git & Publication:** All changes sit uncommitted on `feature/conversational-location-explorer` (plus prior audit reports) awaiting explicit user approval before committing, merging, or pushing.
