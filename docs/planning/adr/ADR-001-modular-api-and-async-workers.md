# ADR-001: Modular FastAPI Platform & Dedicated Containerized Workers (Replacing Unbounded Sync Endpoints)

- **Status:** Proposed (Phase 1 Adoption Target)
- **Date:** 2026-11-28
- **Related Files:** `serve.py`, `backend/api.py`, `Dockerfile`, `dashboard/vercel.json`

## Context
MonsoonVerse currently runs a single-file FastAPI application (`backend/api.py`) where `async def simulate_endpoint` executes CPU-bound PyTorch rollouts directly on the asyncio event loop, and deployment relies on Vercel for static SPA hosting while backend execution is containerised via `Dockerfile` (`python:3.12-slim` + CPU PyTorch). Future capabilities require multi-hour GRIB2/NetCDF ingestion (ECMWF/GFS/ERA5), COG raster tiling, model verification suites, and scheduled alerting—workloads incompatible with Vercel serverless execution duration limits (300s Hobby / configurable up to 800s–1800s Fluid Compute on paid tiers, without large native `ecCodes`/`GDAL` containers) and equally unsuited to early 20-microservice fragmentation.

## Decision
1. Keep **Vercel** strictly for the static React/Vite frontend (`dashboard/`) + CDN edge assets.
2. Evolve `backend/` into a **modular FastAPI monolith** partitioned by domain routers (`weather`, `monsoon`, `hazards`, `agriculture`, `hydrology`, `research`, `verification`, `assistant`, `alerts`, `developer`, plus preserved `/health` & `/simulate` R1 contracts).
3. Wrap `/simulate` synchronous PyTorch inference inside bounded `starlette.concurrency.run_in_threadpool` immediately in Phase 1 so concurrent HTTP health/data requests never stall.
4. Offload ingestion pipelines, `cfgrib`/`xarray` regridding, multi-day ERA5/CMIP6 extractions, model verification, and alert evaluation into **dedicated containerized Python worker processes** (`Dockerfile` base) coordinated via Redis job IDs (`202 Accepted` + status polling).

## Alternatives Considered
- **Vercel Serverless Python Functions:** Rejected due to cold starts, dependency size caps (PyTorch + GDAL + ecCodes), and execution duration ceilings on multi-file NetCDF/GRIB processing.
- **20 Independent Microservices:** Rejected for premature operational overhead, schema duplication, and cross-service latency before user traffic warrants separation.

## Consequences
- **Positive:** Preserves single-command local debugging (`serve.py`), keeps heavy compute strictly async and horizontally scalable via worker replicas, avoids serverless timeouts.
- **Negative / Cost:** Requires running a managed container host (e.g., Cloud Run / ECS / Fly.io) + Redis alongside Vercel rather than a single static host.
