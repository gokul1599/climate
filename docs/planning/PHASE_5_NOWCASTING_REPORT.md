# PHASE 5 — NOWCASTING REPORT

**Date:** 2026-11-29

- **IMD Radar, Lightning & District Nowcast:** Gated at `NOT_CONFIGURED` until IMD API credentials & static IP are provisioned; never infers precipitation rates from uncalibrated radar color palettes.
- **NASA FIRMS (`NowcastAndFIRMSAdapter`):** Supports VIIRS/MODIS active-fire products (`5,000 transactions / 10 min` limit, `NASA_FIRMS_MAP_KEY` required), deduplicates detections, preserves `processing_status` (`NRT` vs `SCIENCE_QUALITY`), and attaches explicit hotspot disclaimer (not independent confirmation of wildfire).
