# PHASE 3.1 — DATA REPRESENTATIVENESS REPORT

**Date:** 2026-11-28

| Dashboard Page | Data Evidence Classification | Underlying Source | Spatial & Temporal Scope |
|---|---|---|---|
| **Weather Intelligence** | `LIVE_POINT_FORECAST` (NWP) / `NOT_CONFIGURED` (IMD) | NOAA GFS `0.25°` India subset (`2026-11-28T06:00Z`) | 26 Indian city points, 0–120h lead |
| **Forecast Trust Center** | `LIVE_POINT_FORECAST` / `INSUFFICIENT_VERIFICATION_DATA` | NOAA GFS `0.25°` + ECMWF index metadata | 26 city points; `0/20` matched obs pairs |
| **Monsoon Intelligence** | `LIVE_POINT_FORECAST` (`SELECTED_CITY_SAMPLE_MEAN`) / `INSUFFICIENT_DATA` (Onset, Anomalies, Active/Break, IVT) | NOAA GFS `0.25°` 26-city sample; IMD & climatology absent | 26 city points (NOT complete gridded coverage) |
| **Extreme Events** | `LIVE_POINT_FORECAST` (`EXPERIMENTAL_RISK`) / `NOT_CONFIGURED` (IMD Warnings & Cyclones) / `INSUFFICIENT_DATA` (SPI) | NOAA GFS `0.25°` 26-city screen; IMD absent | 26 city points; zero official warnings synthesized |
