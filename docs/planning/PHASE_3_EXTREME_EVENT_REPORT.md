# PHASE 3 — EXTREME EVENT REPORT

**Date:** 2026-11-28

## 1. Unified Hazard Engine (`UnifiedHazardEngine`)
- Enforces `dedupe_key` deduplication, internal lifecycle transitions (`MONITORING`, `WATCH`, `WARNING`, `ACTIVE`, `UPDATED`, `EXPIRED`, `CLOSED`), and immutable `HazardEventUpdate` history (severity escalations append history rather than deleting prior records).
- Strictly separates `OFFICIAL_SOURCE` (`is_official=True`) from `EXPERIMENTAL_RISK` (`is_official=False`, carrying `"Experimental Model Risk Signal — NOT an Official IMD Warning"`).

## 2. Hazard Thresholds & Criteria
- **Extreme Rainfall (24h, IMD):** `>= 64.5 mm/24h` (`HEAVY`), `>= 115.6 mm/24h` (`VERY_HEAVY`), `>= 204.5 mm/24h` (`EXTREMELY_HEAVY`). Strictly separated from hourly rates (`mm/h`).
- **Heatwave (IMD):** Plains `Tmax >= 40°C` (Coastal `>= 37°C`, Hills `>= 30°C`) with departure `+4.5..+6.4°C` (`HEATWAVE`) or `>= +6.5°C` (`SEVERE_HEATWAVE`), or absolute plains `>= 45°C` / `>= 47°C`. Returns `INSUFFICIENT_DATA` when climatology normal is absent above base threshold.
- **Cold Wave (IMD):** Plains `Tmin <= 10°C` (Hills `<= 0°C`) with departure `-4.5..-6.4°C` (`COLD_WAVE`) or `<= -6.5°C` (`SEVERE_COLD_WAVE`), or absolute plains `<= 4°C` / `<= 2°C`.
- **Drought (SPI):** Gamma distribution (Thom 1958) + Abramowitz-Stegun normal quantile transform (`compute_spi_gamma`), gated at `>= 30` historical years (`INSUFFICIENT_DATA` otherwise; zero invented soil moisture).
- **Cyclone Intelligence:** Chronological track sorting (`sort_cyclone_track_chronologically`); returns empty active list with `INSUFFICIENT_DATA` notice when official IMD cyclone bulletins are unconfigured.
