-- Migration 006 (UP): Phase 5 Earth Twin, Ocean, Air Quality, Nowcasting & Exposure Metadata Schema
-- Large NetCDF / Zarr / COG / PMTiles files remain in Object Storage referenced by artifact_uri.

CREATE TABLE IF NOT EXISTS map_layer_registry (
    layer_id TEXT PRIMARY KEY,
    layer_name TEXT NOT NULL,
    category TEXT NOT NULL,
    data_source TEXT NOT NULL,
    dataset_id TEXT NOT NULL,
    variable TEXT NOT NULL,
    units TEXT NOT NULL,
    temporal_class TEXT NOT NULL,
    spatial_resolution TEXT NOT NULL,
    availability_state TEXT NOT NULL,
    protocol TEXT NOT NULL DEFAULT 'geojson',
    legend JSONB NOT NULL DEFAULT '{}'::jsonb,
    provenance JSONB NOT NULL DEFAULT '{}'::jsonb,
    updated_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS ocean_product_metadata (
    product_id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    provider_id TEXT NOT NULL,
    spatial_resolution TEXT NOT NULL,
    temporal_resolution TEXT NOT NULL,
    depth_levels INTEGER NOT NULL DEFAULT 1,
    variables JSONB NOT NULL DEFAULT '[]'::jsonb,
    license_id TEXT NOT NULL,
    access_status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS marine_warning_records (
    id BIGSERIAL PRIMARY KEY,
    warning_id TEXT NOT NULL,
    provider_id TEXT NOT NULL,
    bulletin_type TEXT NOT NULL,
    region_name TEXT NOT NULL,
    issued_at_utc TIMESTAMPTZ NOT NULL,
    valid_from_utc TIMESTAMPTZ NOT NULL,
    valid_to_utc TIMESTAMPTZ NOT NULL,
    original_text TEXT NOT NULL,
    provenance JSONB NOT NULL DEFAULT '{}'::jsonb,
    UNIQUE (warning_id, issued_at_utc, provider_id)
);

CREATE TABLE IF NOT EXISTS air_quality_stations (
    station_id TEXT PRIMARY KEY,
    provider_id TEXT NOT NULL,
    station_name TEXT NOT NULL,
    city TEXT NOT NULL,
    state TEXT NOT NULL,
    lat DOUBLE PRECISION NOT NULL,
    lon DOUBLE PRECISION NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS air_quality_measurements (
    id BIGSERIAL PRIMARY KEY,
    provider_id TEXT NOT NULL,
    station_id TEXT NOT NULL REFERENCES air_quality_stations(station_id) ON DELETE CASCADE,
    observed_at_utc TIMESTAMPTZ NOT NULL,
    averaging_interval_hours INTEGER NOT NULL,
    pollutant TEXT NOT NULL,
    value DOUBLE PRECISION,
    unit TEXT NOT NULL,
    quality_flag TEXT NOT NULL DEFAULT 'valid',
    is_outlier_flagged BOOLEAN NOT NULL DEFAULT FALSE,
    provenance JSONB NOT NULL DEFAULT '{}'::jsonb,
    UNIQUE (provider_id, station_id, observed_at_utc, pollutant, averaging_interval_hours)
);

CREATE TABLE IF NOT EXISTS lightning_events (
    id BIGSERIAL PRIMARY KEY,
    provider_id TEXT NOT NULL,
    event_time_utc TIMESTAMPTZ NOT NULL,
    lat DOUBLE PRECISION NOT NULL,
    lon DOUBLE PRECISION NOT NULL,
    detection_type TEXT NOT NULL,
    classification TEXT NOT NULL,
    provenance JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS fire_detection_events (
    event_id TEXT PRIMARY KEY,
    provider_id TEXT NOT NULL,
    product_id TEXT NOT NULL,
    satellite TEXT NOT NULL,
    sensor TEXT NOT NULL,
    acq_time_utc TIMESTAMPTZ NOT NULL,
    lat DOUBLE PRECISION NOT NULL,
    lon DOUBLE PRECISION NOT NULL,
    confidence TEXT NOT NULL,
    frp_mw DOUBLE PRECISION,
    daynight TEXT NOT NULL,
    processing_status TEXT NOT NULL,
    provenance JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS exposure_dataset_registry (
    dataset_id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    category TEXT NOT NULL,
    reference_year INTEGER NOT NULL,
    spatial_resolution TEXT NOT NULL,
    license_id TEXT NOT NULL,
    attribution TEXT NOT NULL,
    commercial_allowed BOOLEAN,
    access_status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS exposure_intersection_results (
    intersection_id TEXT PRIMARY KEY,
    hazard_title TEXT NOT NULL,
    hazard_classification TEXT NOT NULL,
    exposure_dataset_id TEXT NOT NULL REFERENCES exposure_dataset_registry(dataset_id),
    region_name TEXT NOT NULL,
    estimated_population_exposure BIGINT,
    affected_asset_count INTEGER NOT NULL DEFAULT 0,
    missing_coverage_pct DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    uncertainty_note TEXT NOT NULL,
    provenance JSONB NOT NULL DEFAULT '{}'::jsonb,
    computed_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
