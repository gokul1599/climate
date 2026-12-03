# PHASE 5 — EARTH TWIN ARCHITECTURE

**Date:** 2026-11-29

- **Map Engine:** `maplibre-gl` + `pmtiles` (`Protocol` registered via `maplibregl.addProtocol('pmtiles', protocol.tile)`) inside `dashboard/src/components/GeoMap.tsx`.
- **2D-Only Constraint:** Zero Three.js or R3F dependencies; existing SVG/D3 `ForecastMap.tsx` preserved for Forecast Studio side-by-side 32×36 comparison.
- **Shared Layer Registry:** `MapLayerDescriptor` in `backend/phase5_contracts.py` covering `boundaries`, `weather`, `ocean`, `air_quality`, `radar`, `exposure` with `TemporalClass`, `ProvenanceMeta`, `protocol` (`geojson` | `pmtiles` | `cog` | `raster_tiles`), `legend`, and `availability_state`.
- **COG & PMTiles Strategy:** PMTiles for vector India admin/OSM infrastructure archives; COG (internal overviews + HTTP Range) for raster SST/population surfaces; NetCDF/Zarr in object storage for multi-depth scientific arrays.
