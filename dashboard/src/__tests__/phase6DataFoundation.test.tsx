/**
 * Phase 6 Frontend Tests — Historical Data Explorer & Central Provider Registry
 */
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('recharts', async () => {
  const actual = await vi.importActual<typeof import('recharts')>('recharts');
  return {
    ...actual,
    ResponsiveContainer: ({ children }: { children: React.ReactNode }) => (
      <div style={{ width: 640, height: 240 }}>{children}</div>
    ),
  };
});

vi.mock('../services/api', () => ({
  fetchCentralProviders: vi.fn(),
  fetchHistoricalJobs: vi.fn(),
  fetchHistoricalSeries: vi.fn(),
  triggerHistoricalIngest: vi.fn(),
  fetchObservationCatalogue: vi.fn().mockResolvedValue({ catalogue: [], imd_portal_probe: {} }),
  fetchObservationStations: vi.fn().mockResolvedValue({ stations: [], count: 0 }),
  triggerGhcnIngest: vi.fn(),
}));

import {
  fetchCentralProviders,
  fetchHistoricalJobs,
  fetchHistoricalSeries,
} from '../services/api';
import { HistoricalDataPage } from '../pages/HistoricalDataPage';

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe('Phase 6 HistoricalDataPage', () => {
  it('renders REANALYSIS badge, central provider registry, jobs, and series metadata', async () => {
    vi.mocked(fetchCentralProviders).mockResolvedValueOnce({
      count: 2,
      providers: [
        {
          provider_id: 'nasa-power',
          display_name: 'NASA POWER Daily Reanalysis',
          supported_products: ['power-daily-merra2-ceres'],
          supported_variables: ['t2m', 'tp'],
          access_method: 'https_json',
          auth_required: false,
          credentials_configured: true,
          license_id: 'US-Public-Domain',
          attribution: 'NASA Langley Research Center',
          expected_update_frequency: 'daily',
          expected_data_latency: '2-4 days',
          geographic_coverage: 'Global (0.5 x 0.625 deg)',
          spatial_resolution: '0.5 deg',
          temporal_resolution: 'daily',
          data_format: 'JSON',
          health_status: 'HEALTHY',
        },
        {
          provider_id: 'copernicus-cds-era5',
          display_name: 'Copernicus CDS ERA5',
          supported_products: ['reanalysis-era5-single-levels'],
          supported_variables: ['t2m', 'tp'],
          access_method: 'cdsapi',
          auth_required: true,
          credentials_configured: false,
          license_id: 'Copernicus-C3S',
          attribution: 'ECMWF / Copernicus',
          expected_update_frequency: 'daily',
          expected_data_latency: '5 days',
          geographic_coverage: 'India Subset (5N-38N, 65E-99E)',
          spatial_resolution: '0.25 deg',
          temporal_resolution: 'hourly/daily',
          data_format: 'NetCDF',
          health_status: 'ACCESS_REQUIRES_CREDENTIALS',
        },
      ],
    });

    vi.mocked(fetchHistoricalJobs).mockResolvedValueOnce({
      count: 1,
      jobs: [
        {
          job_id: 'hist-nasa-power-mumbai-1234',
          provider_id: 'nasa-power',
          dataset_id: 'power-daily-merra2-ceres',
          location_key: 'mumbai',
          variables: ['t2m', 'tp'],
          start_date: '2026-11-01',
          end_date: '2026-11-15',
          status: 'COMPLETED',
          progress_pct: 100,
          records_ingested: 30,
        },
      ],
    });

    vi.mocked(fetchHistoricalSeries).mockResolvedValueOnce({
      location_key: 'mumbai',
      variable: 't2m',
      aggregation: 'daily',
      temporal_class: 'reanalysis',
      missing_count: 1,
      points: [
        {
          valid_date: '2026-11-01',
          value: 28.4,
          unit: 'degC',
          temporal_class: 'reanalysis',
          provisional_status: 'final',
          quality_flag: 'valid',
        },
        {
          valid_date: '2026-11-02',
          value: null,
          unit: 'degC',
          temporal_class: 'reanalysis',
          provisional_status: 'final',
          quality_flag: 'missing',
        },
      ],
    });

    render(<HistoricalDataPage />);

    await waitFor(() => {
      expect(screen.getByText(/Historical Data Explorer/i)).toBeTruthy();
      expect(screen.getByText('REANALYSIS')).toBeTruthy();
      expect(screen.getByText('NASA POWER Daily Reanalysis')).toBeTruthy();
      expect(screen.getByText('ACCESS_REQUIRES_CREDENTIALS')).toBeTruthy();
      expect(screen.getByText('hist-nasa-power-mumbai-1234')).toBeTruthy();
      expect(screen.getByText(/2 points • Missing: 1/i)).toBeTruthy();
    });
  });
});
