# STAGE 1.4 SECURITY AND INTEGRITY REPORT

- **Secret Hygiene:** [.env.example](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/.env.example) contains safe empty placeholders only; `SECRET_LEAKS_FOUND: 0` in `dashboard/dist/assets/*.js`; no secrets printed in logs or reports.
- **Systemd Hardening:** `User=monsoonverse`, `NoNewPrivileges=true`, `PrivateTmp=true`, `ProtectSystem=strict`, `chmod 600` env file documented.
- **Frozen Model SHA-256 Hashes (Unchanged):**
  - `artifacts/local_resnet_v4/model.pt`: `5773532ACA4B9D59F335AA6E547F3F19BA6FF685EA028AC27F7E6D4D3EDFA6F4`
  - `artifacts/local_resnet_v3/model.pt`: `9BE5FF49724110B3BE1483EAA130A6155DDA30A96432F98BFBE1F917F62A0C3E`
  - `artifacts/model.pt`: `1EBA8C5C2F09AA83F98B071872296EAE94C83BF255C48216874DB00EEAF1B208`
- **Database Integrity:** Neon tables intact (`forecast_runs`: `7`, `forecast_point_series`: `848`, `weather_observations`: `1,217`, `observation_revisions`: `145`).
