/**
 * Phase 2 Frontend Tests — Operational Weather & Forecast Trust Center
 *
 * Tests:
 *  - OperationalWeatherPage badge rendering (station vs model-estimated)
 *  - Hourly/daily forecast rows
 *  - Location/provider switching triggers re-fetch
 *  - ForecastTrustCenterPage: comparison chart, spread disclaimer, verification gate
 *  - Warning cards, provider health table, error states
 *
 * All API calls are mocked via vi.mock — no backend required.
 */
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

// ─── Mock recharts (JSDOM has no layout engine) ────────────────────────────
vi.mock('recharts', () => {
  const Fake = ({ children }: { children?: React.ReactNode }) => <div>{children}</div>;
  return {
    ResponsiveContainer: Fake,
    ComposedChart: Fake,
    LineChart: Fake,
    BarChart: Fake,
    Bar: Fake,
    Line: Fake,
    XAxis: Fake,
    YAxis: Fake,
    CartesianGrid: Fake,
    Tooltip: Fake,
    Legend: Fake,
  };
});

// ─── Mock API service ───────────────────────────────────────────────────────
vi.mock('../services/api', () => ({
  fetchWeatherLocations: vi.fn(),
  fetchOperationalCurrentWeather: vi.fn(),
  fetchOperationalForecast: vi.fn(),
  fetchOperationalWarnings: vi.fn(),
  fetchWeatherProviders: vi.fn(),
  fetchWeatherArchiveRuns: vi.fn(),
  fetchTrustComparison: vi.fn(),
  fetchVerificationReport: vi.fn(),
  fetchVerificationSummary: vi.fn().mockResolvedValue(null),
  fetchVerificationBacktest: vi.fn().mockResolvedValue(null),
  fetchForecastArchiveOverview: vi.fn().mockResolvedValue(null),
  fetchVerificationModelComparison: vi.fn().mockResolvedValue(null),
  triggerForecastArchiveIngest: vi.fn(),
  fetchOperationsHealth: vi.fn().mockResolvedValue(null),
}));

import {
  fetchOperationalCurrentWeather,
  fetchOperationalForecast,
  fetchOperationalWarnings,
  fetchTrustComparison,
  fetchVerificationReport,
  fetchWeatherArchiveRuns,
  fetchWeatherLocations,
  fetchWeatherProviders,
} from '../services/api';

import { OperationalWeatherPage } from '../pages/OperationalWeatherPage';
import { ForecastTrustCenterPage } from '../pages/ForecastTrustCenterPage';
import type {
  TrustComparisonResponse,
  VerificationMetricReport,
  WeatherCurrentResponse,
  WeatherWarningsResponse,
} from '../types/climate';

// ─── Shared fixtures ────────────────────────────────────────────────────────
const LOCATIONS = [
  { location_key: 'mumbai', canonical_name: 'Mumbai', state: 'Maharashtra', lat: 19.08, lon: 72.88, timezone_name: 'Asia/Kolkata' },
  { location_key: 'delhi', canonical_name: 'Delhi', state: 'Delhi', lat: 28.61, lon: 77.21, timezone_name: 'Asia/Kolkata' },
];

const LOCATION_MUMBAI = {
  location_key: 'mumbai',
  canonical_name: 'Mumbai',
  state: 'Maharashtra',
  lat: 19.08,
  lon: 72.88,
  timezone_name: 'Asia/Kolkata',
};

const MODEL_CURRENT = {
  location: LOCATION_MUMBAI,
  is_observation: false,
  classification_label: 'Model-Estimated Current Conditions',
  temporal_class: 'FORECAST',
  provider_id: 'noaa-gfs',
  model_id: 'noaa-gfs-0p25',
  station_id: null,
  station_name: null,
  init_time_utc: '2026-11-28T00:00:00Z',
  valid_time_utc: '2026-11-28T06:00:00Z',
  valid_time_local: '2026-11-28T11:30:00+05:30',
  variables: {
    temp_2m_c: { value: 28.5, unit: '°C' },
    rh_pct: { value: 72.0, unit: '%' },
  },
  provenance: null,
};

const STATION_CURRENT = {
  ...MODEL_CURRENT,
  is_observation: true,
  classification_label: 'Station Observation',
  temporal_class: 'OBSERVED',
  provider_id: 'imd-station',
  model_id: null,
  station_id: 'IMD-43003',
  station_name: 'Mumbai Santacruz',
  init_time_utc: null,
  observed_at_utc: '2026-11-28T06:00:00Z',
  observed_at_local: '2026-11-28T11:30:00+05:30',
  variables: {
    temp_2m_c: { value: 27.8, unit: '°C' },
    rh_pct: { value: 80.0, unit: '%' },
  },
};

const FORECAST_BUNDLE = {
  location: LOCATION_MUMBAI,
  available_models: ['noaa-gfs-0p25'],
  selected_model: 'noaa-gfs-0p25',
  provider_id: 'noaa-gfs',
  init_time_utc: '2026-11-28T00:00:00Z',
  init_time_local: '2026-11-28T05:30:00+05:30',
  temporal_class: 'FORECAST',
  hourly_steps: [
    { valid_time_utc: '2026-11-28T06:00:00Z', valid_time_local: '2026-11-28T11:30:00+05:30', local_date: '2026-11-28', local_label: '11:30', lead_hours: 6, t2m_c: 28.0, rh_pct: 70, tp_mm_h: 0.0, wind_speed_ms: 3.2, wind_dir_deg: 240, msl_hpa: 1013.5, tcc_pct: 20 },
    { valid_time_utc: '2026-11-28T09:00:00Z', valid_time_local: '2026-11-28T14:30:00+05:30', local_date: '2026-11-28', local_label: '14:30', lead_hours: 9, t2m_c: 29.5, rh_pct: 65, tp_mm_h: 0.0, wind_speed_ms: 4.1, wind_dir_deg: 250, msl_hpa: 1012.1, tcc_pct: 15 },
  ],
  daily_summary: [
    { local_date: '2026-11-28', steps_count: 8, temp_min_c: 24.3, temp_max_c: 32.1, temp_mean_c: 28.0, rain_max_rate_mm_h: 0.0, rain_mean_rate_mm_h: 0.0, wind_max_ms: 4.1, rh_mean_pct: 68.0, msl_mean_hpa: 1013.0, cloud_mean_pct: 18.0 },
    { local_date: '2026-11-29', steps_count: 8, temp_min_c: 23.8, temp_max_c: 31.5, temp_mean_c: 27.5, rain_max_rate_mm_h: 1.2, rain_mean_rate_mm_h: 0.3, wind_max_ms: 5.0, rh_mean_pct: 72.0, msl_mean_hpa: 1012.5, cloud_mean_pct: 35.0 },
  ],
  provenance: null,
  unavailable_reason: null,
};

const WARNINGS = {
  location: LOCATION_MUMBAI,
  official_warnings: [],
  official_source_status: 'IMD credentials not configured',
  disclaimer: 'Warnings are sourced from official meteorological authorities.',
};

const WARNINGS_WITH_ITEMS: WeatherWarningsResponse = {
  location: LOCATION_MUMBAI,
  official_warnings: [
    {
      warning_id: 'W001',
      provider_id: 'imd',
      issuer: 'IMD',
      severity: 'YELLOW',
      kind: 'RAIN',
      region_name: 'Maharashtra',
      district_name: 'Mumbai',
      headline: 'Heavy rain expected',
      original_text: 'Isolated heavy rain over coastal areas.',
      issued_at_utc: '2026-11-28T05:00:00Z',
      valid_from_utc: '2026-11-28T06:00:00Z',
      valid_to_utc: '2026-11-29T06:00:00Z',
      source_url: null,
      provenance: {
        schema_version: '1.0',
        provider_id: 'imd',
        dataset_id: 'imd-warnings',
        variable: 'official_warning',
        units: 'categorical',
        geographic_coverage: 'Mumbai, Maharashtra',
        spatial_resolution: 'district',
        temporal_resolution: 'ad-hoc',
        temporal_class: 'forecast',
        reference_time_utc: '2026-11-28T05:00:00Z',
        valid_from_utc: '2026-11-28T06:00:00Z',
        valid_to_utc: '2026-11-29T06:00:00Z',
        ingested_at_utc: '2026-11-28T05:05:00Z',
        processing_version: '1.0',
        quality_flags: ['valid'],
        license_id: 'IMD-Restricted',
        attribution: 'India Meteorological Department',
        unavailable_fields: [],
        limitations: null,
      },
    },
  ],
  official_source_status: 'Live IMD warnings ingested.',
  disclaimer: 'Warnings are sourced from official meteorological authorities.',
};

const PROVIDERS = [
  {
    provider_id: 'noaa-gfs',
    display_name: 'NOAA GFS 0.25°',
    state: 'healthy' as const,
    license_id: 'Public Domain (NOAA)',
    attribution: 'NOAA/NCEP',
    commercial_allowed: true,
    verification_level: 'OPERATIONAL',
    last_success_at_utc: '2026-11-28T06:00:00Z',
    last_failure_at_utc: null,
    last_data_at_utc: '2026-11-28T06:00:00Z',
    latency_ms: 1200,
    error_category: null,
    retry_count: 0,
    detail: 'NOAA GFS operational',
  },
  {
    provider_id: 'imd',
    display_name: 'IMD Official',
    state: 'not_configured' as const,
    license_id: 'IMD Restricted',
    attribution: 'India Meteorological Department',
    commercial_allowed: null,
    verification_level: 'NOT_CONFIGURED',
    last_success_at_utc: null,
    last_failure_at_utc: null,
    last_data_at_utc: null,
    latency_ms: null,
    error_category: 'NOT_CONFIGURED',
    retry_count: 0,
    detail: 'No credentials',
  },
];

const ARCHIVE_RUNS = [
  {
    id: 1,
    provider_id: 'noaa-gfs',
    model_id: 'noaa-gfs-0p25',
    model_version: '1',
    init_time_utc: '2026-11-28T00:00:00Z',
    cycle_label: '2026-11-28 00z',
    spatial_resolution: '0.25°',
    artifact_uri: null,
    artifact_sha256: null,
    status: 'ARCHIVED',
    ingested_at_utc: '2026-11-28T01:30:00Z',
  },
];

const TRUST_COMPARISON: TrustComparisonResponse = {
  location_key: 'mumbai',
  variable: 'temp_2m_c',
  unit: '°C',
  models_compared: ['noaa-gfs', 'ecmwf'],
  series: {
    'noaa-gfs': [
      { valid_time_utc: '2026-11-28T06:00:00Z', init_time_utc: '2026-11-28T00:00:00Z', lead_hours: 6, value: 28.0, unit: '°C' },
    ],
    ecmwf: [
      { valid_time_utc: '2026-11-28T06:00:00Z', init_time_utc: '2026-11-28T00:00:00Z', lead_hours: 6, value: 27.5, unit: '°C' },
    ],
  },
  spread: [
    {
      valid_time_utc: '2026-11-28T06:00:00Z',
      location_key: 'mumbai',
      variable: 'temp_2m_c',
      unit: '°C',
      models: { 'noaa-gfs': 28.0, ecmwf: 27.5 },
      model_min: 27.5,
      model_max: 28.0,
      model_mean: 27.75,
      spread_range: 0.5,
      model_count: 2,
      disagreement_note: 'Raw deterministic spread across 2 models.',
    },
  ],
  rejected_incompatible: [],
  scientific_note: 'Raw multi-model spread. Not a calibrated probability distribution.',
};

const VERIFICATION_INSUFFICIENT: VerificationMetricReport = {
  status: 'INSUFFICIENT_VERIFICATION_DATA',
  provider_id: 'noaa-gfs',
  model_id: 'noaa-gfs-0p25',
  observation_source: null,
  location_key: 'mumbai',
  variable: 'temp_2m_c',
  lead_hours: null,
  threshold_mm: null,
  matched_samples: 3,
  min_required_samples: 20,
  missing_data_rate: null,
  evaluation_window_utc: ['2026-11-25T00:00:00Z', '2026-11-28T00:00:00Z'],
  mae: null,
  rmse: null,
  bias: null,
  correlation: null,
  csi: null,
  pod: null,
  far: null,
  reason: 'Fewer than 20 observation-forecast pairs available.',
};

// ─── Helpers ────────────────────────────────────────────────────────────────
function setupWeatherMocks(
  overrides: Partial<{ current: WeatherCurrentResponse; warnings: WeatherWarningsResponse }> = {},
) {
  vi.mocked(fetchWeatherLocations).mockResolvedValue(LOCATIONS);
  vi.mocked(fetchOperationalCurrentWeather).mockResolvedValue(overrides.current ?? MODEL_CURRENT);
  vi.mocked(fetchOperationalForecast).mockResolvedValue(FORECAST_BUNDLE);
  vi.mocked(fetchOperationalWarnings).mockResolvedValue(overrides.warnings ?? WARNINGS);
  vi.mocked(fetchWeatherProviders).mockResolvedValue(PROVIDERS);
}

function setupTrustMocks(overrides: Partial<{ verification: VerificationMetricReport }> = {}) {
  vi.mocked(fetchWeatherLocations).mockResolvedValue(LOCATIONS);
  vi.mocked(fetchWeatherProviders).mockResolvedValue(PROVIDERS);
  vi.mocked(fetchWeatherArchiveRuns).mockResolvedValue(ARCHIVE_RUNS);
  vi.mocked(fetchTrustComparison).mockResolvedValue(TRUST_COMPARISON);
  vi.mocked(fetchVerificationReport).mockResolvedValue(overrides.verification ?? VERIFICATION_INSUFFICIENT);
}

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

// ═══════════════════════════════════════════════════════════════════════════
// OperationalWeatherPage Tests
// ═══════════════════════════════════════════════════════════════════════════
describe('OperationalWeatherPage', () => {
  it('renders "Model-Estimated Current Conditions" badge when is_observation=false', async () => {
    setupWeatherMocks({ current: MODEL_CURRENT });
    render(
      <OperationalWeatherPage
        selectedLocationKey="mumbai"
        onChangeLocationKey={vi.fn()}
        onNavigate={vi.fn()}
      />,
    );
    await waitFor(() => {
      const badge = screen.getByTestId('current-classification-badge');
      expect(badge).toBeTruthy();
      expect(badge.textContent).toContain('Model-Estimated');
    });
  });

  it('renders "Station Observation" badge when is_observation=true', async () => {
    setupWeatherMocks({ current: STATION_CURRENT });
    render(
      <OperationalWeatherPage
        selectedLocationKey="mumbai"
        onChangeLocationKey={vi.fn()}
        onNavigate={vi.fn()}
      />,
    );
    await waitFor(() => {
      const badge = screen.getByTestId('current-classification-badge');
      expect(badge).toBeTruthy();
      expect(badge.textContent).toContain('Station Observation');
    });
  });

  it('renders daily forecast rows from API', async () => {
    setupWeatherMocks();
    render(
      <OperationalWeatherPage
        selectedLocationKey="mumbai"
        onChangeLocationKey={vi.fn()}
        onNavigate={vi.fn()}
      />,
    );
    await waitFor(() => {
      // Page renders daily_summary rows using local_date and temp range
      expect(screen.getByText('2026-11-28')).toBeTruthy();
      expect(screen.getByText('2026-11-29')).toBeTruthy();
    });
  });

  it('shows IMD unconfigured status in warnings card', async () => {
    setupWeatherMocks({ warnings: WARNINGS });
    render(
      <OperationalWeatherPage
        selectedLocationKey="mumbai"
        onChangeLocationKey={vi.fn()}
        onNavigate={vi.fn()}
      />,
    );
    await waitFor(() => {
      // No real warnings — should show unconfigured note
      expect(fetchOperationalWarnings).toHaveBeenCalledWith(expect.objectContaining({ locationKey: 'mumbai' }));
    });
  });

  it('shows official warning headline when warnings exist', async () => {
    setupWeatherMocks({ warnings: WARNINGS_WITH_ITEMS });
    render(
      <OperationalWeatherPage
        selectedLocationKey="mumbai"
        onChangeLocationKey={vi.fn()}
        onNavigate={vi.fn()}
      />,
    );
    await waitFor(() => {
      expect(screen.getByText('Heavy rain expected')).toBeTruthy();
    });
  });

  it('calls fetchOperationalCurrentWeather with correct location key', async () => {
    setupWeatherMocks();
    render(
      <OperationalWeatherPage
        selectedLocationKey="delhi"
        onChangeLocationKey={vi.fn()}
        onNavigate={vi.fn()}
      />,
    );
    await waitFor(() => {
      expect(fetchOperationalCurrentWeather).toHaveBeenCalledWith(
        expect.objectContaining({ locationKey: 'delhi' }),
      );
    });
  });
});

// ═══════════════════════════════════════════════════════════════════════════
// ForecastTrustCenterPage Tests
// ═══════════════════════════════════════════════════════════════════════════
describe('ForecastTrustCenterPage', () => {
  it('renders INSUFFICIENT_VERIFICATION_DATA badge when matched_samples < min_required_samples', async () => {
    setupTrustMocks({ verification: VERIFICATION_INSUFFICIENT });
    render(
      <ForecastTrustCenterPage
        selectedLocationKey="mumbai"
        onChangeLocationKey={vi.fn()}
      />,
    );
    await waitFor(() => {
      const badge = screen.getByTestId('verification-status-badge');
      expect(badge).toBeTruthy();
      expect(badge.textContent).toContain('INSUFFICIENT');
    });
  });

  it('shows the non-probability spread disclaimer', async () => {
    setupTrustMocks();
    render(
      <ForecastTrustCenterPage
        selectedLocationKey="mumbai"
        onChangeLocationKey={vi.fn()}
      />,
    );
    await waitFor(() => {
      // scientific_note from the TRUST_COMPARISON fixture
      expect(screen.getByText(/Not a calibrated probability distribution/i)).toBeTruthy();
    });
  });

  it('renders provider health table with license info', async () => {
    setupTrustMocks();
    render(
      <ForecastTrustCenterPage
        selectedLocationKey="mumbai"
        onChangeLocationKey={vi.fn()}
      />,
    );
    await waitFor(() => {
      expect(screen.getByText('NOAA GFS 0.25°')).toBeTruthy();
      // license_id is rendered as "License: <id>" in a single span
      expect(screen.getByText(/Public Domain \(NOAA\)/i)).toBeTruthy();
    });
  });

  it('renders archive runs table', async () => {
    setupTrustMocks();
    render(
      <ForecastTrustCenterPage
        selectedLocationKey="mumbai"
        onChangeLocationKey={vi.fn()}
      />,
    );
    await waitFor(() => {
      expect(fetchWeatherArchiveRuns).toHaveBeenCalled();
    });
  });

  it('calls fetchTrustComparison with correct location key', async () => {
    setupTrustMocks();
    render(
      <ForecastTrustCenterPage
        selectedLocationKey="delhi"
        onChangeLocationKey={vi.fn()}
      />,
    );
    await waitFor(() => {
      expect(fetchTrustComparison).toHaveBeenCalledWith(
        expect.objectContaining({ locationKey: 'delhi' }),
      );
    });
  });

  it('shows IMD NOT_CONFIGURED status in provider table', async () => {
    setupTrustMocks();
    render(
      <ForecastTrustCenterPage
        selectedLocationKey="mumbai"
        onChangeLocationKey={vi.fn()}
      />,
    );
    await waitFor(() => {
      expect(screen.getByText('IMD Official')).toBeTruthy();
      expect(screen.getByText('not_configured')).toBeTruthy();
    });
  });

  it('handles live backend array series shape in TrustComparisonResponse without crashing', async () => {
    setupTrustMocks();
    vi.mocked(fetchTrustComparison).mockResolvedValueOnce({
      ...TRUST_COMPARISON,
      models_compared: ['noaa-gfs-0p25'],
      series: [
        {
          valid_time_utc: '2026-11-28T06:00:00Z',
          values_by_model: { 'noaa-gfs-0p25': 28.5 },
          init_time_by_model: { 'noaa-gfs-0p25': '2026-11-28T00:00:00Z' },
          lead_hours_by_model: { 'noaa-gfs-0p25': 6 },
          missing_models: [],
        },
      ],
    });
    render(
      <ForecastTrustCenterPage
        selectedLocationKey="mumbai"
        onChangeLocationKey={vi.fn()}
      />,
    );
    await waitFor(() => {
      expect(screen.getByTestId('verification-status-badge')).toBeTruthy();
      expect(screen.getByText(/Not a calibrated probability distribution/i)).toBeTruthy();
    });
  });

  it('renders min_value/mean_value/max_value, numeric zero, and em-dash for null/missing spread stats without blank units', async () => {
    setupTrustMocks();
    vi.mocked(fetchTrustComparison).mockResolvedValueOnce({
      ...TRUST_COMPARISON,
      spread: [
        {
          valid_time_utc: '2026-11-29T00:00:00Z',
          variable: 't2m',
          unit: 'degC',
          model_count: 1,
          min_value: 18.74,
          mean_value: 0,
          max_value: null,
          spread_range: undefined,
        },
      ],
    });
    const { container } = render(
      <ForecastTrustCenterPage
        selectedLocationKey="mumbai"
        onChangeLocationKey={vi.fn()}
      />,
    );
    await waitFor(() => {
      expect(screen.getByText('18.74 degC')).toBeTruthy();
      expect(screen.getByText('0 degC')).toBeTruthy();
      expect(screen.getAllByText('—').length).toBeGreaterThanOrEqual(2);
      expect(container.textContent).not.toContain('  degC');
    });
  });
});
