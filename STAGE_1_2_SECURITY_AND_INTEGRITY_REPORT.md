# STAGE 1.2 SECURITY AND INTEGRITY REPORT

- **Repository Scanner (`python -m monsoon_r1.repo_scan .`):** `PASS`
- **Schema Validator (`python -m monsoon_r1.schema_validator http://127.0.0.1:8000`):** `RESULT: all checks passed` (`health: OK`, 6 canonical/base64 perturbation checks `OK`)
- **Frozen Checkpoint SHA-256 Hashes (Unchanged):**
  - `artifacts/local_resnet_v4/model.pt`: `5773532ACA4B9D59F335AA6E547F3F19BA6FF685EA028AC27F7E6D4D3EDFA6F4`
  - `artifacts/local_resnet_v3/model.pt`: `9BE5FF49724110B3BE1483EAA130A6155DDA30A96432F98BFBE1F917F62A0C3E`
  - `artifacts/model.pt`: `1EBA8C5C2F09AA83F98B071872296EAE94C83BF255C48216874DB00EEAF1B208`
- **Credential Hygiene:** `.env` secrets never printed to logs, API responses, or frontend bundle.
- **Database Integrity:** Non-destructive execution only; Neon persisted forecasts, GHCN/METAR observations, and worker audit tables preserved.
