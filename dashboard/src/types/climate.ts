export type {
  CoverageBounds,
  ProvenanceMeta,
  QualityFlag,
  TemporalClass,
} from './contracts.generated';
export { TEMPORAL_CLASSES } from './contracts.generated';

import type { ProvenanceMeta } from './contracts.generated';

export type NavSection =
  | 'overview'
  | 'earth-twin'
  | 'weather'
  | 'trust'
  | 'monsoon'
  | 'hazards'
  | 'hydrology'
  | 'soil'
  | 'agriculture'
  | 'ocean'
  | 'air-quality'
  | 'nowcast'
  | 'exposure'
  | 'historical'
  | 'forecast'
  | 'scenarios'
  | 'impact'
  | 'saved'
  | 'performance'
  | 'methodology'
  | 'status'
  | 'settings';

export type VariableIndex = 0 | 1 | 2 | 3 | 4 | 5;

export type DisplayLayerKey = 't2m' | 'tp' | 'u10' | 'v10' | 'msl' | 'tcwv' | 'wind';

export type SimulationStatusKind = 'ready' | 'running' | 'success' | 'failed' | 'empty';

export interface MapViewportState {
  zoom: number;
  panX: number;
  panY: number;
}

export interface PlaybackSpeed {
  label: '1×' | '2×' | '4×';
  intervalMs: number;
}

export type PaletteKind = 'thermal' | 'precip' | 'wind' | 'pressure' | 'moisture' | 'diverging';

export interface DisplayLayerMeta {
  key: DisplayLayerKey;
  channelIndex: VariableIndex | null;
  label: string;
  shortLabel: string;
  unit: string;
  apiUnit: string;
  digits: number;
  diffDigits: number;
  palette: PaletteKind;
  description: string;
}

export interface SimulationNotification {
  id: number;
  kind: 'success' | 'error' | 'info';
  title: string;
  detail: string;
}

export interface VariableMeta {
  index: VariableIndex;
  key: 't2m' | 'tp' | 'u10' | 'v10' | 'msl' | 'tcwv';
  label: string;
  shortLabel: string;
  unit: string;
  digits: number;
  palette: PaletteKind;
  description: string;
}

export type ScenarioKey = 'normal' | 'warm_ocean' | 'monsoon_stall' | 'zeros' | 'custom';

export interface ScenarioMeta {
  key: ScenarioKey;
  label: string;
  badge: string;
  isOfficial: boolean;
  description: string;
  box?: [number, number, number, number];
}

export interface CustomPerturbationConfig {
  latMin: number;
  latMax: number;
  lonMin: number;
  lonMax: number;
  deltaT2mK: number;
  deltaTcwvPct: number;
  deltaWindPct: number;
}

export interface SampleWindow {
  id: number;
  label: string;
  init_states: number[][][][]; // [3, 6, 32, 36]
  doy_sincos: [number, number];
}

export interface SimulateResponse {
  rollout: number[][][][]; // [steps, 6, 32, 36]
  inference_ms: number;
  provenance?: ProvenanceMeta | null;
}

export interface RegionalIndicator {
  region: string;
  box: [number, number, number, number];
  gridCells: number;
  normalMeanTp: number;
  perturbedMeanTp: number;
  deltaTp: number;
  normalHeavyCells: number;
  perturbedHeavyCells: number;
  normalHeavyExposurePct?: number;
  perturbedHeavyExposurePct?: number;
  normalPersistentHeavyStreak?: number;
  perturbedPersistentHeavyStreak?: number;
  normalPersistentWetStreak?: number;
  perturbedPersistentWetStreak?: number;
  normalMeanT2mC: number;
  perturbedMeanT2mC: number;
  deltaT2m: number;
  normalHeatStressProxyC?: number;
  perturbedHeatStressProxyC?: number;
  deltaHeatStressProxyC?: number;
  normalHotDays?: number;
  perturbedHotDays?: number;
  normalMeanTcwv: number;
  perturbedMeanTcwv: number;
  deltaTcwv: number;
  normalMeanWind: number;
  perturbedMeanWind: number;
  deltaWind: number;
  normalStrongWindCells?: number;
  perturbedStrongWindCells?: number;
  normalMaxWindMs?: number;
  perturbedMaxWindMs?: number;
}

export interface DayDomainMetric {
  day: number;
  label: string;
  forecastDate?: string;
  shortDate?: string;
  normalMean: number;
  normalMin: number;
  normalMax: number;
  perturbedMean?: number;
  perturbedMin?: number;
  perturbedMax?: number;
  anomalyMean?: number;
  normalMeanRain: number;
  normalPeakRain: number;
  perturbedMeanRain?: number;
  perturbedPeakRain?: number;
}

export interface DayRegionMetric {
  day: number;
  label: string;
  forecastDate?: string;
  shortDate?: string;
  normalValue: number;
  perturbedValue?: number;
  anomaly?: number;
}

export interface GridCellSelection {
  latIdx: number;
  lonIdx: number;
  lat: number;
  lon: number;
}

export interface DbStatus {
  connected: boolean;
  provider: string;
  mode: string;
  database?: string;
  run_count?: number;
  last_run_at?: string | null;
  detail?: string;
}

export interface SavedSimulationRun {
  id: number;
  created_at: string;
  name: string;
  scenario: string;
  window_id: number;
  window_label: string;
  doy_sincos: number[];
  steps: number;
  inference_ms: number;
  model_version: string;
  configuration: Record<string, unknown>;
  regional_summary: RegionalIndicator[];
  anomalies?: RegionalIndicator[] | null;
  notes: string;
  provenance?: ProvenanceMeta | null;
}

export interface TenDayChannelMetric {
  channel: string;
  rmse: number;
  mae: number;
  bias: number;
  corr: number;
  spatial_corr_mean: number;
  spatial_var_ratio: number;
  rmse_persist: number;
  rmse_clim: number;
  ss_vs_persist: number;
  ss_vs_clim: number;
  ss_vs_best: number;
  valid_samples: number;
  invalid_count: number;
}

export interface TenDayLeadEntry {
  day: number;
  mean_ss_vs_best: number;
  mean_ss_vs_persist: number;
  mean_ss_vs_clim: number;
  precip_10mm: {
    csi_model: number;
    csi_persist: number;
    csi_clim: number;
    csi_skill: number;
    precision: number;
    recall: number;
    pred_event_freq: number;
    true_event_freq: number;
  };
  channels: TenDayChannelMetric[];
}

export interface TenDayMetrics {
  model_name: string;
  val_date_start: string;
  val_date_end: string;
  num_windows: number;
  days: TenDayLeadEntry[];
  regional_rmse: Record<string, Record<string, Record<string, number>>>;
}

export interface ValidationResults {
  model_name: string;
  val_date_start: string;
  val_date_end: string;
  num_eval_windows: number;
  validity_failures: number;
  cpu_inference_ms_mean: number;
  cpu_inference_ms_max: number;
  skill: {
    summary: {
      forecast_points_out_of_45: {
        mean_ss: number;
        mean_csi_skill: number;
        rmse_pts: number;
        csi_pts: number;
        points: number;
      };
      anti_blur_points_out_of_10: number;
      beats_persistence_day4: boolean;
    };
  };
  perturbations: {
    null_consistent: boolean;
    null_max_std_diff: number;
    warm_ocean: Record<string, unknown>;
    monsoon_stall: Record<string, unknown>;
    causality_points_out_of_15: number;
  };
}

export interface UncertaintyChannelStats {
  bias: number;
  mae: number;
  rmse: number;
  p05: number;
  p95: number;
}

export interface UncertaintyBands {
  model_name: string;
  method?: string;
  is_probabilistic_ensemble: boolean;
  deterministic_note: string;
  num_windows: number;
  val_date_start: string;
  val_date_end: string;
  leads: {
    day: number;
    channels: Record<string, UncertaintyChannelStats>;
  }[];
}

export interface EvaluationBundle {
  ten_day: TenDayMetrics | null;
  validation: ValidationResults | null;
  model_metadata: {
    model_name: string;
    epoch: number;
    val_loss: number;
    checkpoint_size_bytes: number;
    train_time_s: number;
    train_samples: number;
    val_samples: number;
    config: Record<string, unknown>;
  } | null;
  dataset_metadata: {
    num_days: number;
    date_start: string;
    date_end: string;
    daily_gaps: number;
    grid_shape: [number, number];
    lat_range: [number, number];
    lon_range: [number, number];
    nan_count: number;
    inf_count: number;
  } | null;
  active_model?: {
    active_variant: string;
    model_name: string;
    architecture_summary: string;
    checkpoint_sha256: string | null;
    challenger_available: boolean;
    manifest?: Record<string, unknown> | null;
  } | null;
  incumbent_manifest?: Record<string, unknown> | null;
  incumbent_uncertainty_bands?: UncertaintyBands | null;
  challenger_manifest?: Record<string, unknown> | null;
  challenger_uncertainty_bands?: UncertaintyBands | null;
  model_comparison?: Record<string, unknown> | null;
  operation_70_70_matrix?: Record<string, unknown> | null;
}

export interface CustomExperimentPayload {
  init_states: number[][][][];
  doy_sincos: [number, number];
  steps: number;
  perturbation: number[][][] | null;
}

export interface SystemStatus {
  fastapi: string;
  model_loaded: boolean;
  model_name: string;
  active_variant?: string;
  architecture_summary?: string;
  checkpoint_sha256?: string | null;
  challenger_available?: boolean;
  inference_mode: string;
  assets_present: boolean;
  climatology_loaded: boolean;
  neon: DbStatus;
}

export interface AppSettings {
  reducedMotion: boolean;
  showGeoOverlay: boolean;
  showGridLines: boolean;
  autoSaveToNeon: boolean;
}

export interface LocationMapMarker {
  key: string;
  label: string;
  state: string;
  role: 'user' | 'reference' | 'compare' | 'inspect';
  requestedLat?: number;
  requestedLon?: number;
  latIdx: number;
  lonIdx: number;
  cellLat: number;
  cellLon: number;
  distanceKm: number;
  landSeaMask: number;
  confidence: string;
  sharedCellWith?: string[];
}

export interface LocationExportRecord {
  canonicalName: string;
  state: string;
  role: string;
  requestedLat: number;
  requestedLon: number;
  latIdx: number;
  lonIdx: number;
  cellLat: number;
  cellLon: number;
  distanceKm: number;
  landSeaMask: number;
  confidence: string;
  temperatureC: number;
  rainfallMmDay: number;
  windSpeedMs: number;
  windCompassToward: string;
  windDirectionDeg: number;
  u10Ms: number;
  v10Ms: number;
  pressureHpa: number;
  moistureKgM2: number;
  deltaTpMmDay?: number;
  deltaT2mC?: number;
  deltaWindMs?: number;
  deltaMoistureKgM2?: number;
}

// ---------------------------------------------------------------------------
// Phase 2: Operational Weather Intelligence & Forecast Trust Center Types
// ---------------------------------------------------------------------------

export interface WeatherLocationOption {
  location_key: string;
  canonical_name: string;
  state: string;
  district?: string | null;
  lat: number;
  lon: number;
  timezone_name: string;
}

export interface WeatherCurrentVariable {
  value: number | null;
  unit: string;
  original_value?: number | null;
  original_unit?: string | null;
  accumulation_interval_hours?: number | null;
}

export interface WeatherCurrentResponse {
  location: WeatherLocationOption;
  is_observation: boolean;
  classification_label: string;
  temporal_class: string;
  provider_id: string;
  model_id?: string | null;
  station_id?: string | null;
  station_name?: string | null;
  init_time_utc?: string | null;
  valid_time_utc?: string | null;
  valid_time_local?: string | null;
  observed_at_utc?: string | null;
  observed_at_local?: string | null;
  lead_hours?: number | null;
  variables: Record<string, WeatherCurrentVariable>;
  provenance: ProvenanceMeta | null;
}

export interface WeatherHourlyStep {
  valid_time_utc: string;
  valid_time_local: string;
  local_date: string;
  local_label: string;
  lead_hours: number;
  t2m_c: number | null;
  rh_pct: number | null;
  tp_mm_h: number | null;
  wind_speed_ms: number | null;
  wind_dir_deg: number | null;
  msl_hpa: number | null;
  tcc_pct: number | null;
}

export interface WeatherDailySummary {
  local_date: string;
  steps_count: number;
  temp_min_c: number | null;
  temp_max_c: number | null;
  temp_mean_c: number | null;
  rain_max_rate_mm_h: number | null;
  rain_mean_rate_mm_h: number | null;
  wind_max_ms: number | null;
  rh_mean_pct: number | null;
  msl_mean_hpa: number | null;
  cloud_mean_pct: number | null;
}

export interface WeatherForecastBundle {
  location: WeatherLocationOption;
  available_models: string[];
  selected_model?: string | null;
  provider_id?: string | null;
  init_time_utc?: string | null;
  init_time_local?: string | null;
  temporal_class?: string | null;
  hourly_steps: WeatherHourlyStep[];
  daily_summary: WeatherDailySummary[];
  provenance: ProvenanceMeta | null;
  unavailable_reason?: string | null;
}

export interface WeatherWarningItem {
  warning_id: string;
  provider_id: string;
  issuer: string;
  severity: string;
  kind: string;
  region_name: string;
  district_name?: string | null;
  headline: string;
  original_text: string;
  issued_at_utc: string;
  valid_from_utc: string;
  valid_to_utc: string;
  source_url?: string | null;
  provenance: ProvenanceMeta;
}

export interface WeatherWarningsResponse {
  location: WeatherLocationOption;
  official_warnings: WeatherWarningItem[];
  official_source_status: string;
  disclaimer: string;
}

export interface HydrologyOverviewResponse {
  generated_at_utc: string;
  provider_status: {
    provider_id: string;
    display_name: string;
    credentials_configured: boolean;
    access_status: string;
    note: string;
  };
  stations: {
    station_id: string;
    station_name: string;
    river: string;
    major_basin: string;
    state: string;
    datum_name?: string | null;
    official_danger_level_m?: number | null;
    latest_river_level_m: number | null;
    latest_discharge_m3_s: number | null;
    telemetry_status: string;
  }[];
  reservoirs: {
    reservoir_id: string;
    reservoir_name: string;
    river_basin: string;
    state: string;
    full_capacity_bcm: number | null;
    live_storage_bcm: number | null;
    pct_of_capacity: number | null;
    collection_method: string;
    storage_status: string;
  }[];
  flood_intelligence: {
    classification: string;
    basin_rainfall_context: {
      data_evidence_class: string;
      all_india_city_sample_mean_mm: number | null;
      note: string;
    };
    scientific_note: string;
  };
}

export interface SoilMoistureOverviewResponse {
  generated_at_utc: string;
  location_key: string;
  products: {
    provider_id: string;
    product_id: string;
    product_type: string;
    temporal_class?: string;
    spatial_resolution?: string;
    license?: string;
    access_status: string;
    note: string;
    layers?: {
      variable: string;
      depth_cm: string;
      is_root_zone: boolean;
      unit: string;
      value: number | null;
    }[];
  }[];
  anomaly_status: {
    status: string;
    sample_years: number;
    min_required_years: number;
    reason?: string | null;
  };
  scientific_note: string;
}

export interface AgricultureOverviewResponse {
  generated_at_utc: string;
  location_key: string;
  crop_catalogue: {
    crop_id: string;
    crop_name: string;
    season: string;
    sowing_window: string;
    harvest_window: string;
    typical_duration_days: number;
    kc_ini: number;
    kc_mid: number;
    kc_end: number;
    source_reference: string;
  }[];
  selected_crop: {
    crop_id: string;
    crop_name: string;
    season: string;
    sowing_window: string;
    harvest_window: string;
    source_reference: string;
  };
  crop_stage: {
    status: string;
    stage_name: string;
    kc: number | null;
    days_after_sowing: number | null;
    reason?: string | null;
  };
  agromet_advisories: {
    imd_configured: boolean;
    official_advisories: unknown[];
    status_message: string;
  };
  weather_context: {
    data_evidence_class: string;
    forecast_rain_5d_mm: number | null;
    forecast_tmax_c: number | null;
    forecast_tmin_c: number | null;
  };
  crop_risks: {
    risk_type: string;
    severity: string;
    classification: ScientificClassification;
    detail: string;
  }[];
  irrigation: {
    et0_method: string;
    status: string;
    et0_mm_day?: number;
    kc?: number;
    etc_mm_day: number | null;
    etc_horizon_mm: number | null;
    effective_rainfall_mm: number | null;
    climatic_water_deficit_mm: number | null;
    exact_irrigation_prescription_mm: number | null;
    missing_inputs: string[];
    advisory_note: string;
  };
}

export interface ProviderStatusItem {
  provider_id: string;
  display_name: string;
  state: 'healthy' | 'degraded' | 'stale' | 'unavailable' | 'not_configured';
  license_id: string;
  attribution: string;
  commercial_allowed: boolean | null;
  verification_level: string;
  last_success_at_utc?: string | null;
  last_failure_at_utc?: string | null;
  last_data_at_utc?: string | null;
  latency_ms?: number | null;
  error_category?: string | null;
  retry_count: number;
  detail: string;
}

export interface ForecastArchiveRun {
  id?: number;
  provider_id: string;
  model_id: string;
  model_version: string;
  init_time_utc: string;
  cycle_label: string;
  spatial_resolution: string;
  artifact_uri?: string | null;
  artifact_sha256?: string | null;
  status: string;
  ingested_at_utc?: string;
}

export interface TrustSpreadPoint {
  valid_time_utc: string;
  location_key?: string;
  variable: string;
  unit?: string | null;
  models?: Record<string, number>;
  model_min?: number | null;
  model_max?: number | null;
  model_mean?: number | null;
  min_value?: number | null;
  max_value?: number | null;
  mean_value?: number | null;
  spread_range?: number | null;
  model_count: number;
  disagreement_note?: string;
}

export interface TrustComparisonSeriesRow {
  valid_time_utc: string;
  values_by_model: Record<string, number | null>;
  init_time_by_model?: Record<string, string | null>;
  lead_hours_by_model?: Record<string, number | null>;
  missing_models?: string[];
}

export interface TrustComparisonResponse {
  location_key: string;
  variable: string;
  unit: string | null;
  models_compared: string[];
  series:
    | TrustComparisonSeriesRow[]
    | Record<
        string,
        {
          valid_time_utc: string;
          init_time_utc: string;
          lead_hours: number;
          value: number;
          unit: string;
        }[]
      >;
  spread: TrustSpreadPoint[];
  rejected_incompatible: {
    provider_id: string;
    model_id: string;
    reason: string;
  }[];
  scientific_note: string;
}

export interface VerificationMetricReport {
  status: 'INSUFFICIENT_VERIFICATION_DATA' | 'VERIFIED';
  provider_id: string;
  model_id: string;
  observation_source?: string | null;
  location_key: string;
  variable: string;
  lead_hours?: number | null;
  threshold_mm?: number | null;
  matched_samples: number;
  min_required_samples: number;
  missing_data_rate?: number | null;
  evaluation_window_utc: string[];
  mae?: number | null;
  rmse?: number | null;
  bias?: number | null;
  correlation?: number | null;
  csi?: number | null;
  pod?: number | null;
  far?: number | null;
  reason: string;
}

export type ScientificClassification =
  | 'OFFICIAL_SOURCE'
  | 'OBSERVED'
  | 'MODEL_FORECAST'
  | 'DERIVED_INDICATOR'
  | 'HISTORICAL_ANALYSIS'
  | 'EXPERIMENTAL_RISK'
  | 'INSUFFICIENT_DATA';

export interface MonsoonBulletinItem {
  bulletin_id: string;
  bulletin_type: string;
  classification: ScientificClassification;
  declaration_status: string;
  region_name: string;
  announced_at_utc?: string | null;
  effective_date?: string | null;
  source_name: string;
  source_url?: string | null;
  original_text?: string | null;
  methodology?: string | null;
  uncertainty_note?: string | null;
}

export interface RainfallAggregateItem {
  region_key: string;
  region_name: string;
  region_type: string;
  period_kind: string;
  period_start: string;
  period_end: string;
  area_weighted_mm: number | null;
  unit: string;
  valid_samples: number;
  expected_samples: number;
  missing_coverage_pct: number;
  spatial_aggregation_method: string;
  temporal_accumulation_rule: string;
  classification: ScientificClassification;
  source_name: string;
}

export interface RainfallAnomalyItem {
  region_key: string;
  region_name: string;
  calendar_interval: string;
  observed_or_forecast_mm: number | null;
  climatology_normal_mm: number | null;
  absolute_departure_mm: number | null;
  percentage_departure: number | null;
  standardized_anomaly: number | null;
  baseline_period?: string | null;
  historical_dataset?: string | null;
  sample_coverage_pct: number;
  classification: ScientificClassification;
  reason?: string | null;
}

export interface ActiveBreakAssessment {
  domain_name: string;
  status: string;
  classification: ScientificClassification;
  meteorological_definition: string;
  spatial_domain: string;
  thresholds: string;
  persistence_requirement: string;
  limitations: string;
  consecutive_days_observed: number;
  standardized_index?: number | null;
  is_official_imd_declaration: boolean;
  reason?: string | null;
}

export interface MonsoonOverviewResponse {
  generated_at_utc: string;
  onset_withdrawal: {
    imd_configured: boolean;
    bulletins: MonsoonBulletinItem[];
    scientific_note: string;
  };
  rainfall_distribution: {
    national: RainfallAggregateItem;
    regions: RainfallAggregateItem[];
    scientific_note: string;
  };
  rainfall_anomalies: {
    anomalies: RainfallAnomalyItem[];
    status: string;
    reason: string;
  };
  active_break: ActiveBreakAssessment;
  moisture_circulation: {
    location_key: string;
    ivt: {
      indicator_id: string;
      indicator_name: string;
      value: number | null;
      unit: string;
      classification: ScientificClassification;
      equations: string;
      missing_inputs: string[];
      reason?: string | null;
    };
    surface_indicators: {
      indicator_id: string;
      indicator_name: string;
      value: number | null;
      unit: string;
      classification: ScientificClassification;
      methodology: string;
      note: string;
    }[];
    scientific_note: string;
  };
}

export interface ScientificEvidencePackage {
  package_id: string;
  topic: string;
  region_key: string;
  generated_at_utc: string;
  is_officially_declared: boolean;
  classification: ScientificClassification;
  findings: Record<string, unknown>[];
  supporting_sources: string[];
  circulation_indicators: Record<string, unknown>[];
  missing_data_disclosures: string[];
  uncertainty_assessment: string;
  disclaimer: string;
}

export interface HydrologyOverviewResponse {
  generated_at_utc: string;
  provider_status: {
    provider_id: string;
    display_name: string;
    credentials_configured: boolean;
    access_status: string;
    note: string;
  };
  stations: {
    station_id: string;
    station_name: string;
    river: string;
    major_basin: string;
    state: string;
    datum_name?: string | null;
    official_danger_level_m?: number | null;
    latest_river_level_m: number | null;
    latest_discharge_m3_s: number | null;
    telemetry_status: string;
  }[];
  reservoirs: {
    reservoir_id: string;
    reservoir_name: string;
    river_basin: string;
    state: string;
    full_capacity_bcm: number | null;
    live_storage_bcm: number | null;
    pct_of_capacity: number | null;
    collection_method: string;
    storage_status: string;
  }[];
  flood_intelligence: {
    classification: string;
    basin_rainfall_context: {
      data_evidence_class: string;
      all_india_city_sample_mean_mm: number | null;
      note: string;
    };
    scientific_note: string;
  };
}

export interface SoilMoistureOverviewResponse {
  generated_at_utc: string;
  location_key: string;
  products: {
    provider_id: string;
    product_id: string;
    product_type: string;
    temporal_class?: string;
    spatial_resolution?: string;
    license?: string;
    access_status: string;
    note: string;
    layers?: {
      variable: string;
      depth_cm: string;
      is_root_zone: boolean;
      unit: string;
      value: number | null;
    }[];
  }[];
  anomaly_status: {
    status: string;
    sample_years: number;
    min_required_years: number;
    reason?: string | null;
  };
  scientific_note: string;
}

export interface AgricultureOverviewResponse {
  generated_at_utc: string;
  location_key: string;
  crop_catalogue: {
    crop_id: string;
    crop_name: string;
    season: string;
    sowing_window: string;
    harvest_window: string;
    typical_duration_days: number;
    kc_ini: number;
    kc_mid: number;
    kc_end: number;
    source_reference: string;
  }[];
  selected_crop: {
    crop_id: string;
    crop_name: string;
    season: string;
    sowing_window: string;
    harvest_window: string;
    source_reference: string;
  };
  crop_stage: {
    status: string;
    stage_name: string;
    kc: number | null;
    days_after_sowing: number | null;
    reason?: string | null;
  };
  agromet_advisories: {
    imd_configured: boolean;
    official_advisories: unknown[];
    status_message: string;
  };
  weather_context: {
    data_evidence_class: string;
    forecast_rain_5d_mm: number | null;
    forecast_tmax_c: number | null;
    forecast_tmin_c: number | null;
  };
  crop_risks: {
    risk_type: string;
    severity: string;
    classification: ScientificClassification;
    detail: string;
  }[];
  irrigation: {
    et0_method: string;
    status: string;
    et0_mm_day?: number;
    kc?: number;
    etc_mm_day: number | null;
    etc_horizon_mm: number | null;
    effective_rainfall_mm: number | null;
    climatic_water_deficit_mm: number | null;
    exact_irrigation_prescription_mm: number | null;
    missing_inputs: string[];
    advisory_note: string;
  };
}

export interface HazardEventItem {
  event_id: string;
  hazard_category: string;
  title: string;
  classification: ScientificClassification;
  is_official: boolean;
  lifecycle_state: string;
  lifecycle_note: string;
  severity: string;
  methodology: string;
  region_name: string;
  district_name?: string | null;
  provider_id: string;
  issue_time_utc: string;
  valid_from_utc: string;
  valid_to_utc: string;
  data_coverage_pct: number;
  disclaimer: string;
  history: {
    updated_at_utc: string;
    lifecycle_state: string;
    severity: string;
    summary: string;
  }[];
}

export interface ExtremeEventsSummaryResponse {
  generated_at_utc: string;
  official_warnings_status: {
    imd_configured: boolean;
    official_warnings: unknown[];
    status_message: string;
  };
  unified_events: HazardEventItem[];
  cyclones: {
    active_cyclones: unknown[];
    classification: ScientificClassification;
    status_message: string;
  };
  extreme_rainfall: {
    location_key: string;
    canonical_name: string;
    state: string;
    max_24h_mm: number;
    category: string;
    classification: ScientificClassification;
  }[];
  heatwave: {
    location_key: string;
    canonical_name: string;
    state: string;
    forecast_tmax_c: number;
    category: string;
    basis: string;
    classification: ScientificClassification;
  }[];
  coldwave: {
    location_key: string;
    canonical_name: string;
    state: string;
    forecast_tmin_c: number;
    category: string;
    basis: string;
    classification: ScientificClassification;
  }[];
  drought: {
    spi_1m: {
      status: string;
      spi: number | null;
      accumulation_months: number;
      sample_years: number;
      min_required_years: number;
      distribution: string;
      reason?: string | null;
    };
    classification: ScientificClassification;
    soil_moisture_status: string;
  };
  disclaimer: string;
}

export interface HydrologyOverviewResponse {
  generated_at_utc: string;
  provider_status: {
    provider_id: string;
    display_name: string;
    credentials_configured: boolean;
    access_status: string;
    note: string;
  };
  stations: {
    station_id: string;
    station_name: string;
    river: string;
    major_basin: string;
    state: string;
    datum_name?: string | null;
    official_danger_level_m?: number | null;
    latest_river_level_m: number | null;
    latest_discharge_m3_s: number | null;
    telemetry_status: string;
  }[];
  reservoirs: {
    reservoir_id: string;
    reservoir_name: string;
    river_basin: string;
    state: string;
    full_capacity_bcm: number | null;
    live_storage_bcm: number | null;
    pct_of_capacity: number | null;
    collection_method: string;
    storage_status: string;
  }[];
  flood_intelligence: {
    classification: string;
    basin_rainfall_context: {
      data_evidence_class: string;
      all_india_city_sample_mean_mm: number | null;
      note: string;
    };
    scientific_note: string;
  };
}

export interface SoilMoistureOverviewResponse {
  generated_at_utc: string;
  location_key: string;
  products: {
    provider_id: string;
    product_id: string;
    product_type: string;
    temporal_class?: string;
    spatial_resolution?: string;
    license?: string;
    access_status: string;
    note: string;
    layers?: {
      variable: string;
      depth_cm: string;
      is_root_zone: boolean;
      unit: string;
      value: number | null;
    }[];
  }[];
  anomaly_status: {
    status: string;
    sample_years: number;
    min_required_years: number;
    reason?: string | null;
  };
  scientific_note: string;
}

export interface AgricultureOverviewResponse {
  generated_at_utc: string;
  location_key: string;
  crop_catalogue: {
    crop_id: string;
    crop_name: string;
    season: string;
    sowing_window: string;
    harvest_window: string;
    typical_duration_days: number;
    kc_ini: number;
    kc_mid: number;
    kc_end: number;
    source_reference: string;
  }[];
  selected_crop: {
    crop_id: string;
    crop_name: string;
    season: string;
    sowing_window: string;
    harvest_window: string;
    source_reference: string;
  };
  crop_stage: {
    status: string;
    stage_name: string;
    kc: number | null;
    days_after_sowing: number | null;
    reason?: string | null;
  };
  agromet_advisories: {
    imd_configured: boolean;
    official_advisories: unknown[];
    status_message: string;
  };
  weather_context: {
    data_evidence_class: string;
    forecast_rain_5d_mm: number | null;
    forecast_tmax_c: number | null;
    forecast_tmin_c: number | null;
  };
  crop_risks: {
    risk_type: string;
    severity: string;
    classification: ScientificClassification;
    detail: string;
  }[];
  irrigation: {
    et0_method: string;
    status: string;
    et0_mm_day?: number;
    kc?: number;
    etc_mm_day: number | null;
    etc_horizon_mm: number | null;
    effective_rainfall_mm: number | null;
    climatic_water_deficit_mm: number | null;
    exact_irrigation_prescription_mm: number | null;
    missing_inputs: string[];
    advisory_note: string;
  };
}
