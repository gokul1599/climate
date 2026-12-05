# STAGE 2 OWNER ACTIONS & RESTORATION CHECKLIST

1. **Restore Neon Infrastructure:**
   - Resolve Neon PostgreSQL project quota exhaustion (`ERROR: Your account or project has exceeded the quota`) and Neon S3 account block (`SlowDown: Requests for this account are currently blocked`).
2. **Merge Pending Stage 1 & Stage 2 PRs:**
   - Merge PR #5 (`fix/stage1-ghcn-revision-archival`) if not yet merged, then review and merge `feat/stage2-research-completion`.
3. **Accumulate Verification Samples (`S2-03`):**
   - Run scheduled forecast/observation accumulation until each of the 6 populations reaches **`>= 30` init cycles and `>= 120` matched pairs** to lift `calibration_status: "DEFERRED"`.
   - Tune `ecmwf-ifs-ens` (`step=24`, `step=3`, `step=27`) retrieval into separate or higher-budget steps if >180s persists on GitHub-hosted runners.
4. **Optional External Data Expansions (`S2-04`, `S2-06`):**
   - Configure `CDSAPI_KEY` if direct Copernicus CDS ERA5/ERA5-Land NetCDF retrieval is desired beyond the Open-Meteo Telangana pilot.
   - Authorize regional India CMIP6 NetCDF subset ingestion (`~10-30 MB` per plan) from ESGF nodes to populate `/api/cmip6/projections`.
