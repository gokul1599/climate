# PHASE 4 — AGRICULTURAL INTELLIGENCE REPORT

**Date:** 2026-11-29

- **Official Advisories (`IMDAgrometAdapter`):** Preserves verbatim `original_text`, regional `language`, `institution`, and district/block validity; returns `IMD NOT_CONFIGURED` when portal credentials are absent.
- **Crop Calendar & Stage (`CROP_CATALOGUE`, `determine_crop_stage`):** Reference ICAR-CRIDA / FAO-56 calendars (`rice_kharif`, `wheat_rabi`, `soybean_kharif`, `cotton_kharif`). Returns `CROP_STAGE_UNKNOWN` when farmer `sowing_date` is missing; never substitutes district calendar for farmer-specific growth stage.
- **Crop-Weather Risk:** Screens live NOAA GFS forecast (`t2m`, `tp`) against stage-specific thresholds (`EXPERIMENTAL_RISK`).
