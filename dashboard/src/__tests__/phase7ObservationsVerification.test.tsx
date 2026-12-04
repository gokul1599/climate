/**
 * Phase 7 Frontend Tests — Observation Catalogue & Scientific Verification Panel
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
  fetchObservationCatalogue: vi.fn(),
  fetchObservationStations: vi.fn(),
  triggerGhcnIngest: vi.fn(),
}));

import {
  fetchCentralProviders,
  fetchHistoricalJobs,
  fetchHistoricalSeries,
  fetchObservationCatalogue,
  fetchObservationStations,
} from '../services/api';
import { HistoricalDataPage } from '../pages/HistoricalDataPage';

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe('Phase 7 Observation Source Catalogue in HistoricalDataPage', () => {
  it('renders IMD & NOAA GHCN-Daily observation catalogue and WMO stations', async () => {
    vi.mocked(fetchCentralProviders).mockResolvedValueOnce({ count: 0, providers: [] });
    vi.mocked(fetchHistoricalJobs).mockResolvedValueOnce({ count: 0, jobs: [] });
    vi.mocked(fetchHistoricalSeries).mockResolvedValueOnce({
      location_key: 'mumbai',
      variable: 't2m',
      aggregation: 'daily',
      temporal_class: 'reanalysis',
      missing_count: 0,
      points: [],
    });
    vi.mocked(fetchObservationCatalogue).mockResolvedValueOnce({
      imd_portal_probe: { reachable: false, status: 'TLS_OR_PORTAL_GATED' },
      catalogue: [
        {
          dataset_id: 'imd-gridded-rainfall-0p25',
          provider_id: 'imd',
          product_name: 'IMD 0.25° × 0.25° Daily Gridded Rainfall (Pai et al., 2014)',
          variables: ['tp'],
          temporal_coverage: '1901–2024',
          spatial_coverage: 'India',
          spatial_resolution: '0.25° × 0.25° (135 × 129 grid)',
          native_units: 'mm',
          time_convention: 'IST_0830_24H',
          license_id: 'IMD-Research-NonCommercial',
          redistribution_permitted: false,
          availability_status: 'TLS_OR_PORTAL_GATED',
          suitability: 'PRIMARY_GRIDDED_RAINFALL_VERIFICATION',
        },
        {
          dataset_id: 'noaa-ghcn-daily-india',
          provider_id: 'noaa-ncei',
          product_name: 'NOAA NCEI GHCN-Daily India WMO/GSN Station Network',
          variables: ['tp', 't2m_max', 't2m_min'],
          temporal_coverage: '1901–2026',
          spatial_coverage: 'India',
          spatial_resolution: 'Point Station',
          native_units: 'tenths of mm / degC',
          time_convention: 'LOCAL_SYNOPTIC_DAY',
          license_id: 'US-Gov-Public-Domain',
          redistribution_permitted: true,
          availability_status: 'HEALTHY_LIVE',
          suitability: 'PRIMARY_LIVE_POINT_VERIFICATION',
        },
      ],
    });
    vi.mocked(fetchObservationStations).mockResolvedValueOnce({
      count: 1,
      stations: [
        {
          location_key: 'mumbai',
          station_id: 'IN012070800',
          wmo_id: '43003',
          name: 'BOMBAY/SANTACRUZ',
          lat: 19.117,
          lon: 72.85,
          elevation_m: 14.0,
          region: 'west_coast',
          persisted_observations: 45,
        },
      ],
    });

    render(<HistoricalDataPage />);

    await waitFor(() => {
      expect(screen.getByText(/India Observation Source Catalogue/i)).toBeTruthy();
      expect(screen.getByText('TLS_OR_PORTAL_GATED')).toBeTruthy();
      expect(screen.getByText('HEALTHY_LIVE')).toBeTruthy();
      expect(screen.getByText(/BOMBAY\/SANTACRUZ/i)).toBeTruthy();
      expect(screen.getByText(/Persisted obs: 45/i)).toBeTruthy();
    });
  });
});
