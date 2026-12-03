/**
 * Phase 3 Frontend Tests — Monsoon Intelligence & Extreme Event Intelligence
 */
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('recharts', () => {
  const Fake = ({ children }: { children?: React.ReactNode }) => <div>{children}</div>;
  return {
    ResponsiveContainer: Fake,
    BarChart: Fake,
    Bar: Fake,
    XAxis: Fake,
    YAxis: Fake,
    CartesianGrid: Fake,
    Tooltip: Fake,
  };
});

vi.mock('../services/api', () => ({
  fetchMonsoonOverview: vi.fn(),
  fetchMonsoonEvidencePackage: vi.fn(),
  fetchHazardsSummary: vi.fn(),
}));

import {
  fetchHazardsSummary,
  fetchMonsoonEvidencePackage,
  fetchMonsoonOverview,
} from '../services/api';
import { MonsoonIntelligencePage } from '../pages/MonsoonIntelligencePage';
import { ExtremeEventsPage } from '../pages/ExtremeEventsPage';
import type {
  ExtremeEventsSummaryResponse,
  MonsoonOverviewResponse,
  ScientificEvidencePackage,
} from '../types/climate';

const MOCK_MONSOON: MonsoonOverviewResponse = {
  generated_at_utc: '2026-11-28T10:00:00Z',
  onset_withdrawal: {
    imd_configured: false,
    bulletins: [
      {
        bulletin_id: 'imd-onset-unconfigured',
        bulletin_type: 'onset',
        classification: 'INSUFFICIENT_DATA',
        declaration_status: 'NOT_CONFIGURED',
        region_name: 'Kerala / Southwest Monsoon India',
        source_name: 'India Meteorological Department (IMD)',
        uncertainty_note: 'IMD API credentials not configured; no official onset date fabricated.',
      },
    ],
    scientific_note: 'Official southwest monsoon onset and withdrawal dates are declared exclusively by IMD.',
  },
  rainfall_distribution: {
    national: {
      region_key: 'india',
      region_name: 'All-India Reference Cities',
      region_type: 'national',
      period_kind: 'forecast_horizon',
      period_start: '2026-11-28',
      period_end: '2026-12-03',
      area_weighted_mm: 12.4,
      unit: 'mm',
      valid_samples: 26,
      expected_samples: 26,
      missing_coverage_pct: 0,
      spatial_aggregation_method: 'cos(lat) area-weighted mean',
      temporal_accumulation_rule: '5-day NWP forecast rate integration (mm)',
      classification: 'MODEL_FORECAST',
      source_name: 'NOAA GFS 0.25°',
    },
    regions: [
      {
        region_key: 'west_coast',
        region_name: 'West Coast & Konkan',
        region_type: 'subdivision_group',
        period_kind: 'forecast_horizon',
        period_start: '2026-11-28',
        period_end: '2026-12-03',
        area_weighted_mm: 18.2,
        unit: 'mm',
        valid_samples: 4,
        expected_samples: 4,
        missing_coverage_pct: 0,
        spatial_aggregation_method: 'cos(lat) area-weighted mean',
        temporal_accumulation_rule: '5-day NWP forecast rate integration (mm)',
        classification: 'MODEL_FORECAST',
        source_name: 'NOAA GFS 0.25°',
      },
    ],
    scientific_note: 'Area-weighted across ingested NWP points.',
  },
  rainfall_anomalies: {
    anomalies: [],
    status: 'INSUFFICIENT_DATA',
    reason: 'Verified multi-decade IMD/ERA5 historical rainfall climatology normals are not yet ingested.',
  },
  active_break: {
    domain_name: 'India Monsoon Core Zone',
    status: 'INSUFFICIENT_DATA',
    classification: 'INSUFFICIENT_DATA',
    meteorological_definition: 'Rajeevan et al. (2010) standardized daily rainfall anomaly.',
    spatial_domain: 'Central India',
    thresholds: 'Active: Z >= +1.0; Break: Z <= -1.0',
    persistence_requirement: '>= 3 consecutive days',
    limitations: 'Requires homogeneous daily core-zone rainfall observations.',
    consecutive_days_observed: 0,
    is_official_imd_declaration: false,
    reason: 'Outside JJAS window or insufficient observations.',
  },
  moisture_circulation: {
    location_key: 'mumbai',
    ivt: {
      indicator_id: 'ivt',
      indicator_name: 'Integrated Vapor Transport (IVT)',
      value: null,
      unit: 'kg m-1 s-1',
      classification: 'INSUFFICIENT_DATA',
      equations: 'IVT = (1/g) * sqrt((∫ q·u dp)^2 + (∫ q·v dp)^2)',
      missing_inputs: ['pressure_level_q', 'pressure_level_u', 'pressure_level_v'],
      reason: 'IVT requires >= 3 pressure levels.',
    },
    surface_indicators: [
      {
        indicator_id: 'surface_specific_humidity',
        indicator_name: '2m Specific Humidity (q_2m)',
        value: 14.2,
        unit: 'g/kg',
        classification: 'DERIVED_INDICATOR',
        methodology: 'Magnus-Tetens',
        note: 'Surface moisture proxy only — NOT vertically integrated moisture transport (IVT).',
      },
    ],
    scientific_note: 'Surface-only fields never substituted for IVT.',
  },
};

const MOCK_EVIDENCE: ScientificEvidencePackage = {
  package_id: 'evpkg-west_coast',
  topic: 'Regional Monsoon & Rainfall Assessment',
  region_key: 'west_coast',
  generated_at_utc: '2026-11-28T10:00:00Z',
  is_officially_declared: false,
  classification: 'MODEL_FORECAST',
  findings: [],
  supporting_sources: ['NOAA GFS 0.25°'],
  circulation_indicators: [],
  missing_data_disclosures: ['IMD official onset/withdrawal (credentials unconfigured)'],
  uncertainty_assessment: 'Forecast-only assessment.',
  disclaimer: 'Not an official warning.',
};

const MOCK_HAZARDS: ExtremeEventsSummaryResponse = {
  generated_at_utc: '2026-11-28T10:00:00Z',
  official_warnings_status: {
    imd_configured: false,
    official_warnings: [],
    status_message: 'IMD portal credentials & static IP whitelist not configured; zero official warnings fabricated.',
  },
  unified_events: [
    {
      event_id: 'exp-rain-chennai-2026112800',
      hazard_category: 'EXTREME_RAINFALL',
      title: 'Model 24h Heavy Rainfall Signal (72.0 mm/24h) — Chennai',
      classification: 'EXPERIMENTAL_RISK',
      is_official: false,
      lifecycle_state: 'MONITORING',
      lifecycle_note: 'Internal lifecycle state.',
      severity: 'HEAVY',
      methodology: 'IMD 24h intensity thresholds',
      region_name: 'Tamil Nadu',
      district_name: 'Chennai',
      provider_id: 'noaa-gfs',
      issue_time_utc: '2026-11-28T00:00:00Z',
      valid_from_utc: '2026-11-28T00:00:00Z',
      valid_to_utc: '2026-11-29T00:00:00Z',
      data_coverage_pct: 100,
      disclaimer: 'Experimental Model Risk Signal — NOT an Official IMD Warning.',
      history: [],
    },
  ],
  cyclones: {
    active_cyclones: [],
    classification: 'INSUFFICIENT_DATA',
    status_message: 'Official IMD cyclone bulletins unconfigured; no active cyclone track or cone fabricated.',
  },
  extreme_rainfall: [
    {
      location_key: 'chennai',
      canonical_name: 'Chennai',
      state: 'Tamil Nadu',
      max_24h_mm: 72.0,
      category: 'HEAVY',
      classification: 'EXPERIMENTAL_RISK',
    },
  ],
  heatwave: [
    {
      location_key: 'chennai',
      canonical_name: 'Chennai',
      state: 'Tamil Nadu',
      forecast_tmax_c: 31.2,
      category: 'NONE',
      basis: 'Below IMD coastal heatwave criteria',
      classification: 'MODEL_FORECAST',
    },
  ],
  coldwave: [
    {
      location_key: 'shimla',
      canonical_name: 'Shimla',
      state: 'Himachal Pradesh',
      forecast_tmin_c: 5.1,
      category: 'NONE',
      basis: 'Above IMD plains cold-wave criteria',
      classification: 'MODEL_FORECAST',
    },
  ],
  drought: {
    spi_1m: {
      status: 'INSUFFICIENT_DATA',
      spi: null,
      accumulation_months: 1,
      sample_years: 0,
      min_required_years: 30,
      distribution: 'Gamma (Thom 1958)',
      reason: 'SPI requires >= 30 historical years.',
    },
    classification: 'INSUFFICIENT_DATA',
    soil_moisture_status: 'NOT_INGESTED (no soil moisture invented)',
  },
  disclaimer: 'Experimental model-derived hazard signals are strictly separated from official IMD warnings.',
};

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe('Phase 3 Monsoon Intelligence & Extreme Events Pages', () => {
  it('renders MonsoonIntelligencePage with honest IMD unconfigured badge, area-weighted table, and IVT gate', async () => {
    vi.mocked(fetchMonsoonOverview).mockResolvedValue(MOCK_MONSOON);
    vi.mocked(fetchMonsoonEvidencePackage).mockResolvedValue(MOCK_EVIDENCE);

    render(<MonsoonIntelligencePage selectedLocationKey="mumbai" onChangeLocationKey={vi.fn()} />);

    await waitFor(() => {
      expect(screen.getByTestId('monsoon-imd-status-badge').textContent).toContain('IMD NOT_CONFIGURED');
      expect(screen.getAllByText('West Coast & Konkan').length).toBeGreaterThan(0);
      expect(screen.getByTestId('active-break-status-badge').textContent).toContain('INSUFFICIENT_DATA');
      expect(screen.getByText(/IVT requires >= 3 pressure levels/i)).toBeTruthy();
    });
  });

  it('renders ExtremeEventsPage separating official IMD warnings from experimental model signals and SPI gate', async () => {
    vi.mocked(fetchHazardsSummary).mockResolvedValue(MOCK_HAZARDS);

    render(<ExtremeEventsPage />);

    await waitFor(() => {
      expect(screen.getByTestId('hazards-separation-badge')).toBeTruthy();
      expect(screen.getByText(/Experimental Model Risk Signal — NOT an Official IMD Warning/i)).toBeTruthy();
      expect(screen.getByText(/SPI requires >= 30 historical years/i)).toBeTruthy();
    });
  });
});
