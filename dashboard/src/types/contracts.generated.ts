/* AUTO-GENERATED FROM backend/contracts.py via scripts/export_contract_types.py — DO NOT EDIT MANUALLY */

export type TemporalClass = 'observation' | 'reanalysis' | 'forecast' | 'projection' | 'scenario' | 'historical_replay';

export type QualityFlag = 'valid' | 'preliminary' | 'stale' | 'interpolated' | 'missing' | 'unvalidated_proxy' | 'degraded_provider';

export interface CoverageBounds {
  region_name: string;
  crs: string;
  lat_min: number;
  lat_max: number;
  lon_min: number;
  lon_max: number;
  [key: string]: unknown;
}

export interface ProvenanceMeta {
  schema_version: '1.0';
  provider_id: string;
  dataset_id: string;
  variable: string;
  units: string;
  geographic_coverage: CoverageBounds | string;
  spatial_resolution: string;
  temporal_resolution: string;
  temporal_class: TemporalClass;
  reference_time_utc?: string | null;
  valid_from_utc?: string | null;
  valid_to_utc?: string | null;
  ingested_at_utc?: string | null;
  source_timezone?: string | null;
  source_timestamp_raw?: string | null;
  processing_version: string;
  quality_flags: QualityFlag[];
  license_id: string;
  attribution: string;
  source_record_id?: string | null;
  unavailable_fields: string[];
  limitations?: string | null;
  [key: string]: unknown;
}

export const TEMPORAL_CLASSES: readonly TemporalClass[] = [
  'observation',
  'reanalysis',
  'forecast',
  'projection',
  'scenario',
  'historical_replay',
];
