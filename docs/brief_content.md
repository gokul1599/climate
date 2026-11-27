# MonsoonVerse Technical Brief — Grounded Source Content

**Project:** MonsoonVerse — Multiverse of Monsoon (`gokul1599/climate`, Yugaantar Track 2)  
**Promoted Default Model:** `MonsoonVerse-LocalResNet-v4` (`seed=123`, `313,030` parameters, SHA-256 `5773532a...fa6f4`)  
**Protocol A (`52` windows, `2020–2021` zero-leakage):** `65.56 / 70` total (`27.14` RMSE `/30`, `15.00` Heavy-Rain CSI `/15`, `10.00` Anti-Blur `/10`, `13.41` Causality `/15`), `13/13` `warm_ocean`, `2/13` `monsoon_stall`, `100%` null consistency, `50.21 ms` mean offline CPU rollout latency.  
**Preserved Variants:** `MonsoonVerse-LocalResNet-v3` (`64.49 / 70`) and `MonsoonVerse-ClimResCNN` (`39.87 / 70`, incumbent baseline).  
**API Contract & Dashboard:** `POST/GET /health`, `POST /simulate` (`steps 1..14`, `SCORE_STEPS = 10`, `<20 MB` bounded JSON lists or `b64`, unit-strict K / mm/d / m/s / Pa / kg/m²), offline-capable without PostgreSQL, plus a 9-page React/TypeScript dashboard with WCAG 2 A/AA verification (`0` axe violations), synchronized comparison maps, playback (`D0..D10`), cell inspector, Stress Explorer, custom R1 JSON Lab, CSV/PNG/PDF/JSON exports, and optional Neon persistence.
