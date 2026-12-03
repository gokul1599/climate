# STAGE 1.3 SECURITY AND INTEGRITY REPORT

## Security & Secret Hygiene
- **Tracked Configuration:** [.env.example](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/.env.example) contains safe empty placeholders only (`MONSOONVERSE_S3_BUCKET=`, `MONSOONVERSE_S3_ENDPOINT=`, `MONSOONVERSE_S3_ACCESS_KEY_ID=`, `MONSOONVERSE_S3_SECRET_ACCESS_KEY=`, `MONSOONVERSE_S3_RETENTION_DAYS=90`).
- **Frontend Bundle Scan (`dashboard/dist/assets/*.js`):** `SECRET_LEAKS_FOUND: 0`.
- **Container & Storage Controls:** `Dockerfile.worker` runs as non-root `workeruser`; `storage.py` enforces path-traversal guards, key validation, content-type/size checks, and bounded `boto3` timeouts (`10s` connect / `30s` read).

## Database Integrity (Live Neon PostgreSQL)
- **Migrations:** `001` through `010` present (`_down.sql` siblings intact); zero destructive drops/truncations executed.
- **Row Counts Verified:** `forecast_runs`: `7`, `forecast_ingestion_jobs`: `25`, `forecast_point_series`: `848`, `weather_observations`: `1,217`, `observation_revisions`: `145`, `worker_heartbeats`: `7`.

## Frozen Model Checkpoints (SHA-256 Unchanged)
- `artifacts/local_resnet_v4/model.pt`: `5773532ACA4B9D59F335AA6E547F3F19BA6FF685EA028AC27F7E6D4D3EDFA6F4`
- `artifacts/local_resnet_v3/model.pt`: `9BE5FF49724110B3BE1483EAA130A6155DDA30A96432F98BFBE1F917F62A0C3E`
- `artifacts/model.pt`: `1EBA8C5C2F09AA83F98B071872296EAE94C83BF255C48216874DB00EEAF1B208`

## Final Status
- **Gates G14 & G15:** `PASS`
