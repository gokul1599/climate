# Phase 7 — India Observation Source Catalogue

## Live Accessibility & Licensing Audit
| Dataset ID | Provider | Variables | Spatial / Temporal | Native Units & Time Convention | License & Redistribution | Live Probe Status |
|---|---|---|---|---|---|---|
| `imd-gridded-rainfall-0p25` | IMD | `tp` | 0.25° × 0.25° (`135 × 129`), 1901–2024 | `mm` (24h ending 08:30 IST / 03:00 UTC) | `IMD-Research-NonCommercial` (Redistribution: No) | `TLS_OR_PORTAL_GATED` (`imdpune.gov.in` failed TLS local issuer cert chain) |
| `imd-dsp-station-obs` | IMD DSP | `tp`, `t2m_max`, `t2m_min`, `rh`, `ws10m` | Point Station, Operational/Historical | `mm`, `degC`, `%`, `m/s` (`IST_0830_24H`) | `IMD-DSP-Restricted` (Redistribution: No) | `PORTAL_REGISTRATION_REQUIRED` (`dsp.imdpune.gov.in` HTTP 200 login portal) |
| `noaa-ghcn-daily-india` | NOAA NCEI | `tp`, `t2m_max`, `t2m_min`, `tavg` | Point Station (3,807 IN stations, 1901–2026-11) | `PRCP` 0.1 mm, `TMAX/TMIN` 0.1 degC (`08:30 IST` = `03:00 UTC`) | `US-Gov-Public-Domain` / WMO Res. 40 (Redistribution: Yes) | `HEALTHY_LIVE` (HTTPS 200; verified `IN009010100` through `2026-11-18`) |
| `imd-gridded-temp-1p0` | IMD | `t2m_max`, `t2m_min` | 1.0° × 1.0°, 1951–2024 | `degC` (`IST_CALENDAR_DAY`) | `IMD-Research-NonCommercial` (Redistribution: No) | `TLS_OR_PORTAL_GATED` |

## Citations
- Pai, D. S., et al. (2014), *Mausam*, 65(1), 1–18.
- Menne, M. J., et al. (2012), *J. Atmos. Oceanic Technol.*, 29, 897–910.
- Srivastava, A. K., et al. (2009), *Atmos. Sci. Lett.*, 10, 249–254.
