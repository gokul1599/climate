/**
 * Phase 8 Frontend Tests — Operational Forecast Archive & Model Comparison in ForecastTrustCenterPage
 */
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('recharts', () => {
  const Fake = ({ children }: { children?: React.ReactNode }) => <div>{children}</div>;
  return {
    ResponsiveContainer: Fake,
    LineChart: Fake,
    Line: Fake,
    XAxis: Fake,
    YAxis: Fake,
    CartesianGrid: Fake,
    Tooltip: Fake,
    Legend: Fake,
  };
});

vi.mock('../services/api', () => ({
  fetchWeatherLocations: vi.fn().mockResolvedValue([]),
  fetchWeatherProviders: vi.fn().mockResolvedValue([]),
  fetchWeatherArchiveRuns: vi.fn().mockResolvedValue([]),
  fetchTrustComparison: vi.fn().mockResolvedValue({
    location_key: 'bengaluru',
    variable: 't2m',
    unit: 'degC',
    models_compared: [],
    series: [],
    spread: [],
    rejected_incompatible: [],
    summary_stats: { model_count: 0, spread_mean: 0 },
  }),
  fetchVerificationReport: vi.fn().mockResolvedValue({
    status: 'INSUFFICIENT_VERIFICATION_DATA',
    model_id: 'noaa-gfs-0p25',
    matched_samples: 0,
    min_required_samples: 20,
    reason: 'No paired observations',
  }),
  fetchVerificationSummary: vi.fn().mockResolvedValue(null),
  fetchVerificationBacktest: vi.fn().mockResolvedValue(null),
  fetchForecastArchiveOverview: vi.fn().mockResolvedValue({
    runs: [],
    jobs: [],
    coverage: [
      {
        provider_id: 'noaa-gfs',
        model_id: 'noaa-gfs-0p25',
        variable: 't2m',
        point_count: 48,
        min_valid_utc: '2026-11-29T00:00:00Z',
        max_valid_utc: '2026-11-30T00:00:00Z',
      },
    ],
  }),
  fetchVerificationModelComparison: vi.fn().mockResolvedValue({
    location_key: 'bengaluru',
    variable: 't2m_max',
    lead_hours: 24,
    models: [
      {
        model_id: 'noaa-gfs-0p25',
        trust_state: 'INSUFFICIENT_DATA',
        forecast_points_available: 8,
        observation_points_available: 45,
        matched_samples: 0,
        min_required_samples: 20,
      },
      {
        model_id: 'ecmwf-ifs-0p25',
        trust_state: 'COLLECTING_FORECASTS',
        forecast_points_available: 0,
        observation_points_available: 45,
        matched_samples: 0,
        min_required_samples: 20,
      },
    ],
  }),
  triggerForecastArchiveIngest: vi.fn(),
  fetchOperationsHealth: vi.fn().mockResolvedValue({
    workers: [
      {
        worker_id: 'wsl-linux-worker-1',
        host_os: 'Linux 6.18.33.2-microsoft-standard-WSL2',
        eccodes_available: true,
        status: 'IDLE',
      },
    ],
    observation_coverage: [],
    observation_revision_count: 145,
    storage: {
      backend: 'local_artifact_object_store',
      durable_production_storage: false,
      warning: 'LocalArtifactObjectStore active (development only)',
    },
    eccodes_host: { available: true },
  }),
}));

import { ForecastTrustCenterPage } from '../pages/ForecastTrustCenterPage';

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe('Phase 8 Forecast Archive & Model Comparison UI', () => {
  it('renders archived GFS point coverage and GFS vs IFS trust states', async () => {
    render(
      <ForecastTrustCenterPage
        selectedLocationKey="bengaluru"
        onChangeLocationKey={() => {}}
      />,
    );

    await waitFor(() => {
      expect(screen.getByText(/Phase 8 Operational Forecast Archive/i)).toBeTruthy();
      expect(screen.getAllByText('noaa-gfs-0p25').length).toBeGreaterThan(0);
      expect(screen.getByText('ecmwf-ifs-0p25')).toBeTruthy();
      expect(screen.getByText('COLLECTING_FORECASTS')).toBeTruthy();
      expect(screen.getByText('48')).toBeTruthy();
    });
  });
});
