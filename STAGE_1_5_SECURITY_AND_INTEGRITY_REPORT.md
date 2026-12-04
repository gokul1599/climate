# STAGE 1.5 SECURITY AND INTEGRITY REPORT (NEON REVISION)

- **Secret & Env Hygiene:** [.gitignore](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/.gitignore) excludes `.env`, `.env.local`, `worker.env`, `*.env` (preserving `!.env.example`); [.env.example](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/.env.example) contains safe Neon placeholders only; `SECRET_LEAKS_FOUND: 0` in `dashboard/dist/assets/*.js`.
- **Frozen Model SHA-256 Hashes (Verified Unchanged):**
  - `artifacts/local_resnet_v4/model.pt`: `5773532ACA4B9D59F335AA6E547F3F19BA6FF685EA028AC27F7E6D4D3EDFA6F4`
  - `artifacts/local_resnet_v3/model.pt`: `9BE5FF49724110B3BE1483EAA130A6155DDA30A96432F98BFBE1F917F62A0C3E`
  - `artifacts/model.pt`: `1EBA8C5C2F09AA83F98B071872296EAE94C83BF255C48216874DB00EEAF1B208`
- **Database Integrity:** Neon RLS, migrations `001`–`010`, and persisted forecast/observation tables preserved intact.
