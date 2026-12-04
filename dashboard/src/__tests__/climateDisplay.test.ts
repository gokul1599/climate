import { describe, expect, it } from 'vitest';
import {
  computeDifferenceGrid,
  computeOverviewAtmosphericSummary,
  computeSharedScale,
  computeSymmetricDivergingScale,
  convertChannelValue,
  extractCellWeatherDetails,
  extractDisplayGrid,
  extractWindVectors,
  findMatchingRegions,
  getStateFrameForDay,
  kelvinToCelsius,
  pascalToHpa,
  windCompassPoint,
  windDirectionTowardDeg,
  windSpeedMs,
} from '../utils/climateDisplay';
import { SampleWindow } from '../types/climate';

function makeSyntheticState(baseTempK = 300.15, tp = 4.0, u = 3.0, v = 4.0, mslPa = 101325, tcwv = 42): number[][][] {
  return [
    Array.from({ length: 32 }, (_, i) => Array.from({ length: 36 }, (_, j) => baseTempK + i * 0.05 + j * 0.01)),
    Array.from({ length: 32 }, (_, i) => Array.from({ length: 36 }, (_, j) => tp + (i === 10 && j === 10 ? 12 : 0))),
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => u)),
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => v)),
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => mslPa)),
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => tcwv)),
  ];
}

describe('Physical Display Unit Conversions', () => {
  it('converts Kelvin to Celsius cleanly', () => {
    expect(kelvinToCelsius(273.15)).toBeCloseTo(0, 6);
    expect(kelvinToCelsius(300.15)).toBeCloseTo(27.0, 6);
    expect(convertChannelValue('t2m', 298.15, false)).toBeCloseTo(25.0, 6);
    // Temperature difference in K equals difference in C
    expect(convertChannelValue('t2m', 2.5, true)).toBeCloseTo(2.5, 6);
  });

  it('converts Pascal to hPa cleanly for both values and differences', () => {
    expect(pascalToHpa(101325)).toBeCloseTo(1013.25, 4);
    expect(convertChannelValue('msl', 100500, false)).toBeCloseTo(1005.0, 4);
    expect(convertChannelValue('msl', -250, true)).toBeCloseTo(-2.5, 4);
  });

  it('keeps tp, u10, v10, tcwv unchanged', () => {
    expect(convertChannelValue('tp', 14.2)).toBeCloseTo(14.2, 6);
    expect(convertChannelValue('u10', -4.5)).toBeCloseTo(-4.5, 6);
    expect(convertChannelValue('tcwv', 51.3)).toBeCloseTo(51.3, 6);
  });
});

describe('Wind Speed & Airflow-Toward Direction', () => {
  it('computes vector magnitude and compass direction accurately', () => {
    expect(windSpeedMs(3, 4)).toBeCloseTo(5.0, 6);
    expect(windDirectionTowardDeg(5, 0)).toBeCloseTo(90, 6);
    expect(windCompassPoint(90)).toBe('E');
    expect(windDirectionTowardDeg(0, 5)).toBeCloseTo(0, 6);
    expect(windCompassPoint(0)).toBe('N');
    expect(windDirectionTowardDeg(-5, 0)).toBeCloseTo(270, 6);
    expect(windCompassPoint(270)).toBe('W');
    expect(windDirectionTowardDeg(0, -5)).toBeCloseTo(180, 6);
    expect(windCompassPoint(180)).toBe('S');
    expect(windDirectionTowardDeg(3, 3)).toBeCloseTo(45, 6);
    expect(windCompassPoint(45)).toBe('NE');
  });

  it('extracts deterministic subsampled wind vectors from actual grid values', () => {
    const state = makeSyntheticState(300.15, 2.0, 6.0, 8.0);
    const pts = extractWindVectors(state, 4);
    expect(pts.length).toBeGreaterThan(20);
    expect(pts[0].speedMs).toBeCloseTo(10.0, 5);
    expect(pts[0].bearingDeg).toBeCloseTo(windDirectionTowardDeg(6, 8), 5);
  });
});

describe('Shared Map Comparison Scales & Difference Grid', () => {
  it('computes equal min/max scale across Prime and Multiverse grids', () => {
    const s1 = makeSyntheticState(298.15);
    const s2 = makeSyntheticState(303.15);
    const g1 = extractDisplayGrid(s1, 't2m');
    const g2 = extractDisplayGrid(s2, 't2m');
    const scale = computeSharedScale(g1, g2);
    expect(scale.min).toBeCloseTo(25.0, 2);
    expect(scale.max).toBeGreaterThan(31.0);
    // Difference = Multiverse - Prime
    const diff = computeDifferenceGrid(g2, g1);
    expect(diff[0][0]).toBeCloseTo(5.0, 4);
    const divScale = computeSymmetricDivergingScale(diff);
    expect(divScale.min).toBeCloseTo(-divScale.extent, 5);
    expect(divScale.max).toBeCloseTo(divScale.extent, 5);
    expect(divScale.extent).toBeCloseTo(5.0, 4);
  });
});

describe('Overview Summary & All-Variable Cell Inspector', () => {
  it('computes domain, regional, and cell atmospheric summaries in display units', () => {
    const state = makeSyntheticState(300.15, 5.0, 3.0, 4.0, 100800, 45.0);
    const domain = computeOverviewAtmosphericSummary(state, null, null);
    expect(domain.aggregationKind).toBe('grid_mean');
    expect(domain.cellCount).toBe(32 * 36);
    expect(domain.temperatureC).toBeGreaterThan(27.0);
    expect(domain.windSpeedMs).toBeCloseTo(5.0, 5);
    expect(domain.pressureHpa).toBeCloseTo(1008.0, 3);
    expect(domain.moistureKgM2).toBeCloseTo(45.0, 5);

    const cellSummary = computeOverviewAtmosphericSummary(state, null, {
      latIdx: 10,
      lonIdx: 10,
      lat: 16.5,
      lon: 75.5,
    });
    expect(cellSummary.aggregationKind).toBe('selected_cell');
    expect(cellSummary.rainfallMmDay).toBeCloseTo(17.0, 4);

    const cellDetails = extractCellWeatherDetails(state, {
      latIdx: 8,
      lonIdx: 22,
      lat: 14.5,
      lon: 87.5,
    });
    expect(cellDetails.matchingRegions).toContain('Bay of Bengal');
    expect(cellDetails.pressureHpa).toBeCloseTo(1008.0, 3);
    expect(findMatchingRegions(36.5, 66.5)).toEqual([]);
  });

  it('resolves D0 initialization frame cleanly without confusing it with D1..D10 rollout', () => {
    const init = makeSyntheticState(295.15);
    const d1 = makeSyntheticState(300.15);
    const win: SampleWindow = {
      id: 0,
      label: 'Test',
      init_states: [init, init, init],
      doy_sincos: [0, 1],
    };
    const frame0 = getStateFrameForDay([d1], -1, win);
    const frame1 = getStateFrameForDay([d1], 0, win);
    expect(frame0?.[0][0][0]).toBeCloseTo(295.15, 4);
    expect(frame1?.[0][0][0]).toBeCloseTo(300.15, 4);
  });
});
