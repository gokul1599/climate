-- Migration 004 (UP): Phase 3 Monsoon Intelligence & Extreme Event Intelligence Schema
-- Reuses canonical ProvenanceMeta JSONB & TemporalClass contracts.
-- Large gridded NetCDF/GRIB2/Zarr arrays remain in Object Storage (artifact_uri).

CREATE TABLE IF NOT EXISTS monsoon_bulletins (
    id BIGSERIAL PRIMARY KEY,
    bulletin_id TEXT NOT NULL,
    bulletin_type TEXT NOT NULL,
    classification TEXT NOT NULL,
    declaration_status TEXT NOT NULL,
    region_name TEXT NOT NULL,
    announced_at_utc TIMESTAMPTZ,
    effective_date DATE,
    source_name TEXT NOT NULL,
    source_url TEXT,
    original_text TEXT,
    methodology TEXT,
    uncertainty_note TEXT,
    provenance JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (bulletin_id, bulletin_type, region_name)
);

CREATE TABLE IF NOT EXISTS rainfall_climatology (
    id BIGSERIAL PRIMARY KEY,
    region_key TEXT NOT NULL,
    region_type TEXT NOT NULL,
    baseline_period TEXT NOT NULL,
    dataset_id TEXT NOT NULL,
    calendar_interval TEXT NOT NULL,
    normal_mm DOUBLE PRECISION NOT NULL,
    std_mm DOUBLE PRECISION,
    sample_years INTEGER NOT NULL,
    provenance JSONB NOT NULL DEFAULT '{}'::jsonb,
    UNIQUE (region_key, region_type, baseline_period, dataset_id, calendar_interval)
);

CREATE TABLE IF NOT EXISTS rainfall_aggregates (
    id BIGSERIAL PRIMARY KEY,
    region_key TEXT NOT NULL,
    region_type TEXT NOT NULL,
    period_kind TEXT NOT NULL,
    period_start DATE NOT NULL,
    period_end DATE NOT NULL,
    area_weighted_mm DOUBLE PRECISION,
    valid_samples INTEGER NOT NULL,
    expected_samples INTEGER NOT NULL,
    missing_coverage_pct DOUBLE PRECISION NOT NULL,
    classification TEXT NOT NULL,
    source_name TEXT NOT NULL,
    provenance JSONB NOT NULL DEFAULT '{}'::jsonb,
    computed_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (region_key, region_type, period_kind, period_start, period_end, source_name)
);

CREATE TABLE IF NOT EXISTS atmospheric_indicators (
    id BIGSERIAL PRIMARY KEY,
    indicator_id TEXT NOT NULL,
    indicator_name TEXT NOT NULL,
    region_key TEXT NOT NULL,
    valid_time_utc TIMESTAMPTZ NOT NULL,
    value DOUBLE PRECISION,
    unit TEXT NOT NULL,
    classification TEXT NOT NULL,
    methodology TEXT NOT NULL,
    pressure_levels_hpa JSONB NOT NULL DEFAULT '[]'::jsonb,
    missing_inputs JSONB NOT NULL DEFAULT '[]'::jsonb,
    provenance JSONB NOT NULL DEFAULT '{}'::jsonb,
    UNIQUE (indicator_id, region_key, valid_time_utc)
);

CREATE TABLE IF NOT EXISTS hazard_events (
    event_id TEXT PRIMARY KEY,
    dedupe_key TEXT NOT NULL UNIQUE,
    hazard_category TEXT NOT NULL,
    title TEXT NOT NULL,
    classification TEXT NOT NULL,
    is_official BOOLEAN NOT NULL DEFAULT FALSE,
    lifecycle_state TEXT NOT NULL,
    severity TEXT NOT NULL,
    methodology TEXT NOT NULL,
    region_name TEXT NOT NULL,
    district_name TEXT,
    provider_id TEXT NOT NULL,
    issue_time_utc TIMESTAMPTZ NOT NULL,
    valid_from_utc TIMESTAMPTZ NOT NULL,
    valid_to_utc TIMESTAMPTZ NOT NULL,
    updated_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    observed_start_utc TIMESTAMPTZ,
    source_bulletin TEXT,
    forecast_run_id BIGINT REFERENCES forecast_runs(id) ON DELETE SET NULL,
    data_coverage_pct DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    disclaimer TEXT NOT NULL,
    provenance JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_hazard_events_cat_valid
    ON hazard_events (hazard_category, valid_to_utc DESC);

CREATE TABLE IF NOT EXISTS hazard_event_history (
    id BIGSERIAL PRIMARY KEY,
    event_id TEXT NOT NULL REFERENCES hazard_events(event_id) ON DELETE CASCADE,
    updated_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    lifecycle_state TEXT NOT NULL,
    severity TEXT NOT NULL,
    summary TEXT NOT NULL,
    source_bulletin_id TEXT
);

CREATE INDEX IF NOT EXISTS idx_hazard_event_history_eid
    ON hazard_event_history (event_id, updated_at_utc DESC);

CREATE TABLE IF NOT EXISTS cyclone_tracks (
    id BIGSERIAL PRIMARY KEY,
    cyclone_id TEXT NOT NULL,
    name TEXT NOT NULL,
    basin TEXT NOT NULL DEFAULT 'North Indian Ocean',
    point_type TEXT NOT NULL,
    valid_time_utc TIMESTAMPTZ NOT NULL,
    lat DOUBLE PRECISION NOT NULL,
    lon DOUBLE PRECISION NOT NULL,
    max_wind_kt DOUBLE PRECISION,
    central_pressure_hpa DOUBLE PRECISION,
    category TEXT,
    cone_radius_km DOUBLE PRECISION,
    classification TEXT NOT NULL,
    provenance JSONB NOT NULL DEFAULT '{}'::jsonb,
    UNIQUE (cyclone_id, point_type, valid_time_utc)
);

CREATE TABLE IF NOT EXISTS monsoon_ai_evidence_packages (
    package_id TEXT PRIMARY KEY,
    topic TEXT NOT NULL,
    region_key TEXT NOT NULL,
    generated_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    is_officially_declared BOOLEAN NOT NULL DEFAULT FALSE,
    classification TEXT NOT NULL,
    findings JSONB NOT NULL DEFAULT '[]'::jsonb,
    supporting_sources JSONB NOT NULL DEFAULT '[]'::jsonb,
    missing_data_disclosures JSONB NOT NULL DEFAULT '[]'::jsonb,
    uncertainty_assessment TEXT NOT NULL
);
