/**
 * Phase 5 Frontend Tests — Earth Twin 2D, Ocean, Air Quality, Nowcasting & Exposure
 */
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('../components/GeoMap', () => ({
  GeoMap: () => <div data-testid="geomap-mock">2D MapLibre GeoMap</div>,
}));

vi.mock('../services/api', () => ({
  fetchEarthTwinLayers: vi.fn(),
  fetchEarthTwinLiveCities: vi.fn(),
  fetchOceanOverview: vi.fn(),
  fetchAirQualityOverview: vi.fn(),
  fetchNowcastOverview: vi.fn(),
  fetchExposureOverview: vi.fn(),
}));

import {
  fetchAirQualityOverview,
  fetchEarthTwinLayers,
  fetchEarthTwinLiveCities,
  fetchExposureOverview,
  fetchNowcastOverview,
  fetchOceanOverview,
} from '../services/api';
import { EarthTwinPage } from '../pages/EarthTwinPage';
import { OceanPage } from '../pages/OceanPage';
import { AirQualityPage } from '../pages/AirQualityPage';
import { NowcastPage } from '../pages/NowcastPage';
import { ExposurePage } from '../pages/ExposurePage';

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe('Phase 5 Earth Twin, Ocean, Air Quality, Nowcasting & Exposure Pages', () => {
  it('renders EarthTwinPage with MapLibre 2D container and shared layer registry', async () => {
    vi.mocked(fetchEarthTwinLayers).mockResolvedValue({
      layers: [
        {
          layer_id: 'india-admin-boundaries',
          layer_name: 'India States & UTs',
          category: 'boundaries',
          protocol: 'pmtiles',
          spatial_resolution: 'vector',
          availability_state: 'AVAILABLE',
        },
      ],
    });
    vi.mocked(fetchEarthTwinLiveCities).mockResolvedValue({ type: 'FeatureCollection', features: [] });

    render(<EarthTwinPage />);
    await waitFor(() => {
      expect(screen.getByTestId('earth-twin-badge')).toBeTruthy();
      expect(screen.getByTestId('geomap-mock')).toBeTruthy();
      expect(screen.getByText('India States & UTs')).toBeTruthy();
    });
  });

  it('renders OceanPage, AirQualityPage, NowcastPage, and ExposurePage with honest gates', async () => {
    vi.mocked(fetchOceanOverview).mockResolvedValue({
      access_status: 'ACCESS_REQUIRES_CREDENTIALS',
      scientific_note: 'CMEMS Indian Ocean subset.',
      products: [
        {
          product_id: 'GLOBAL_ANALYSISFORECAST_PHY_001_024',
          display_name: 'Global Ocean Physics',
          spatial_resolution: '0.083 deg',
          temporal_resolution: 'Hourly',
          license: 'Copernicus Marine Open Licence',
          variables: ['thetao'],
        },
      ],
      imd_marine_warnings: { status_message: 'IMD Marine unconfigured.' },
    });
    vi.mocked(fetchAirQualityOverview).mockResolvedValue({
      scientific_note: 'CPCB vs OpenAQ separated.',
      sources: [
        {
          provider_id: 'cpcb-india',
          display_name: 'CPCB National AQI',
          authority: 'Primary Indian AQI Authority',
          access_status: 'ACCESS_REQUIRES_CREDENTIALS',
          note: 'Indian CPCB AQI only.',
        },
      ],
    });
    vi.mocked(fetchNowcastOverview).mockResolvedValue({
      imd_radar: { status: 'NOT_CONFIGURED', note: 'IMD Radar unconfigured.' },
      imd_lightning: { status: 'NOT_CONFIGURED', note: 'IMD Lightning unconfigured.' },
      nasa_firms: { status: 'ACCESS_REQUIRES_CREDENTIALS', note: 'VIIRS hotspots.' },
    });
    vi.mocked(fetchExposureOverview).mockResolvedValue({
      scientific_note: 'Hazard != Exposure != Vulnerability.',
      datasets: [
        {
          dataset_id: 'worldpop-india-1km',
          display_name: 'WorldPop 1 km',
          reference_year: 2020,
          spatial_resolution: '1 km',
          license_id: 'CC-BY-4.0',
          attribution: 'WorldPop',
        },
      ],
      intersections: [],
    });

    render(<OceanPage />);
    await waitFor(() => expect(screen.getByTestId('ocean-status-badge').textContent).toContain('ACCESS_REQUIRES_CREDENTIALS'));
    cleanup();

    render(<AirQualityPage />);
    await waitFor(() => expect(screen.getByTestId('aq-method-badge')).toBeTruthy());
    cleanup();

    render(<NowcastPage />);
    await waitFor(() => expect(screen.getByTestId('nowcast-radar-badge').textContent).toContain('NOT_CONFIGURED'));
    cleanup();

    render(<ExposurePage />);
    await waitFor(() => expect(screen.getByTestId('exposure-separation-badge')).toBeTruthy());
  });
});
