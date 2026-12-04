/**
 * Phase 4 Frontend Tests — Hydrology, Soil Moisture & Agriculture Pages
 */
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('../services/api', () => ({
  fetchHydrologyOverview: vi.fn(),
  fetchSoilMoistureOverview: vi.fn(),
  fetchAgricultureOverview: vi.fn(),
}));

import {
  fetchAgricultureOverview,
  fetchHydrologyOverview,
  fetchSoilMoistureOverview,
} from '../services/api';
import { HydrologyPage } from '../pages/HydrologyPage';
import { SoilMoisturePage } from '../pages/SoilMoisturePage';
import { AgriculturePage } from '../pages/AgriculturePage';

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe('Phase 4 Hydrology, Soil Moisture & Agriculture Pages', () => {
  it('renders HydrologyPage with CWC credential gate and separated river/reservoir tables', async () => {
    vi.mocked(fetchHydrologyOverview).mockResolvedValue({
      generated_at_utc: '2026-11-29T03:00:00Z',
      provider_status: {
        provider_id: 'cwc-nwdp',
        display_name: 'CWC / NWDP',
        credentials_configured: false,
        access_status: 'ACCESS_REQUIRES_CREDENTIALS',
        note: 'CWC/NWDP telemetry credentials are not configured.',
      },
      stations: [
        {
          station_id: 'CWC-DEL-01',
          station_name: 'Delhi Railway Bridge',
          river: 'Yamuna',
          major_basin: 'Ganga',
          state: 'Delhi',
          official_danger_level_m: 205.33,
          latest_river_level_m: null,
          latest_discharge_m3_s: null,
          telemetry_status: 'NOT_CONFIGURED',
        },
      ],
      reservoirs: [
        {
          reservoir_id: 'CWC-RES-BHAKRA',
          reservoir_name: 'Bhakra',
          river_basin: 'Indus',
          state: 'Himachal Pradesh',
          full_capacity_bcm: 6.229,
          live_storage_bcm: null,
          pct_of_capacity: null,
          collection_method: 'manual_daily',
          storage_status: 'NOT_CONFIGURED',
        },
      ],
      flood_intelligence: {
        classification: 'INSUFFICIENT_DATA',
        basin_rainfall_context: { data_evidence_class: 'LIVE_POINT_FORECAST', all_india_city_sample_mean_mm: 3.6, note: '' },
        scientific_note: 'River stage and discharge are distinct variables.',
      },
    });

    render(<HydrologyPage />);
    await waitFor(() => {
      expect(screen.getByTestId('hydrology-provider-badge').textContent).toContain('ACCESS_REQUIRES_CREDENTIALS');
      expect(screen.getByText('Delhi Railway Bridge')).toBeTruthy();
      expect(screen.getByText('Bhakra')).toBeTruthy();
    });
  });

  it('renders SoilMoisturePage separating ERA5-Land reanalysis from SMAP 0-5cm surface retrieval', async () => {
    vi.mocked(fetchSoilMoistureOverview).mockResolvedValue({
      generated_at_utc: '2026-11-29T03:00:00Z',
      location_key: 'mumbai',
      products: [
        {
          provider_id: 'copernicus-cds-era5-land',
          product_id: 'reanalysis-era5-land',
          product_type: 'REANALYSIS_SOIL_WATER_ESTIMATE',
          access_status: 'ACCESS_REQUIRES_CREDENTIALS',
          note: 'Hourly land reanalysis.',
          layers: [{ variable: 'swvl1', depth_cm: '0-7 cm', is_root_zone: false, unit: 'm3/m3', value: null }],
        },
        {
          provider_id: 'nasa-nsidc-smap',
          product_id: 'SPL3SMP_E-v006',
          product_type: 'SATELLITE_SURFACE_RETRIEVAL',
          access_status: 'ACCESS_REQUIRES_CREDENTIALS',
          note: 'Surface L-band retrieval (~0-5 cm ONLY).',
          layers: [{ variable: 'soil_moisture', depth_cm: '0-5 cm (L-band surface)', is_root_zone: false, unit: 'm3/m3', value: null }],
        },
      ],
      anomaly_status: { status: 'INSUFFICIENT_DATA', sample_years: 0, min_required_years: 10, reason: 'Requires >= 10 years.' },
      scientific_note: 'Surface wetness and root-zone water availability are distinct.',
    });

    render(<SoilMoisturePage selectedLocationKey="mumbai" />);
    await waitFor(() => {
      expect(screen.getByTestId('soil-separation-badge')).toBeTruthy();
      expect(screen.getByText('REANALYSIS_SOIL_WATER_ESTIMATE')).toBeTruthy();
      expect(screen.getByText('SATELLITE_SURFACE_RETRIEVAL')).toBeTruthy();
    });
  });

  it('renders AgriculturePage with CROP_STAGE_UNKNOWN when sowing date is missing and FAO-56 ET0', async () => {
    vi.mocked(fetchAgricultureOverview).mockResolvedValue({
      generated_at_utc: '2026-11-29T03:00:00Z',
      location_key: 'mumbai',
      crop_catalogue: [
        {
          crop_id: 'wheat_rabi',
          crop_name: 'Wheat (Rabi)',
          season: 'Rabi',
          sowing_window: 'Nov 01 – Dec 15',
          harvest_window: 'Mar 20 – Apr 25',
          typical_duration_days: 125,
          kc_ini: 0.3,
          kc_mid: 1.15,
          kc_end: 0.4,
          source_reference: 'FAO-56',
        },
      ],
      selected_crop: {
        crop_id: 'wheat_rabi',
        crop_name: 'Wheat (Rabi)',
        season: 'Rabi',
        sowing_window: 'Nov 01 – Dec 15',
        harvest_window: 'Mar 20 – Apr 25',
        source_reference: 'FAO-56',
      },
      crop_stage: {
        status: 'CROP_STAGE_UNKNOWN',
        stage_name: 'CROP_STAGE_UNKNOWN',
        kc: null,
        days_after_sowing: null,
        reason: 'Sowing date not provided.',
      },
      agromet_advisories: {
        imd_configured: false,
        official_advisories: [],
        status_message: 'IMD Agromet Advisory API credentials not configured.',
      },
      weather_context: {
        data_evidence_class: 'LIVE_POINT_FORECAST',
        forecast_rain_5d_mm: 0,
        forecast_tmax_c: 31.2,
        forecast_tmin_c: 22.1,
      },
      crop_risks: [],
      irrigation: {
        et0_method: 'FAO-56 Hargreaves-Samani',
        status: 'INSUFFICIENT_DATA',
        etc_mm_day: null,
        etc_horizon_mm: null,
        effective_rainfall_mm: 0,
        climatic_water_deficit_mm: null,
        exact_irrigation_prescription_mm: null,
        missing_inputs: ['crop_stage_kc'],
        advisory_note: 'Cannot compute stage-specific ETc without sowing_date.',
      },
    });

    render(<AgriculturePage selectedLocationKey="mumbai" />);
    await waitFor(() => {
      expect(screen.getByTestId('agri-stage-badge').textContent).toContain('CROP_STAGE_UNKNOWN');
      expect(screen.getByText(/IMD NOT_CONFIGURED/i)).toBeTruthy();
    });
  });
});
