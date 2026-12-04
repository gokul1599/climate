import {
  DisplayLayerKey,
  DisplayLayerMeta,
  GridCellSelection,
  RegionalIndicator,
  SampleWindow,
} from '../types/climate';

export const GRID_LAT = Array.from({ length: 32 }, (_, i) => 6.5 + i);
export const GRID_LON = Array.from({ length: 36 }, (_, j) => 65.5 + j);

export const WIND_DIRECTION_CONVENTION =
  'Airflow toward vector (+u10 eastward, +v10 northward)';

export const REGION_BOXES: { name: string; box: [number, number, number, number]; focus: string }[] = [
  {
    name: 'Western Ghats & Konkan',
    box: [10, 20, 72, 77],
    focus: 'Orographic monsoon inflow & coastal heavy rainfall belt',
  },
  {
    name: 'Central India Monsoon Core',
    box: [18, 26, 75, 85],
    focus: 'Core rainfed agricultural zone sensitive to monsoon breaks',
  },
  {
    name: 'Indo-Gangetic Plain',
    box: [24, 31, 75, 88],
    focus: 'Alluvial basin heat exposure & monsoon trough rainfall',
  },
  {
    name: 'Northeast India',
    box: [22, 29, 88, 97],
    focus: 'High-precipitation moisture convergence foothills',
  },
  {
    name: 'Bay of Bengal',
    box: [8, 20, 82, 94],
    focus: 'Primary cyclogenesis & warm-ocean moisture source box',
  },
  {
    name: 'Arabian Sea',
    box: [8, 20, 65, 75],
    focus: 'Cross-equatorial Somali jet & monsoon stall box',
  },
];

export const DISPLAY_LAYERS: DisplayLayerMeta[] = [
  {
    key: 't2m',
    channelIndex: 0,
    label: '2m Temperature',
    shortLabel: 'Temp',
    unit: '°C',
    apiUnit: 'K',
    digits: 1,
    diffDigits: 2,
    palette: 'thermal',
    description: 'Daily mean 2m air temperature (converted from Kelvin to °C for display).',
  },
  {
    key: 'tp',
    channelIndex: 1,
    label: 'Total Precipitation',
    shortLabel: 'Rain',
    unit: 'mm/day',
    apiUnit: 'mm/day',
    digits: 2,
    diffDigits: 2,
    palette: 'precip',
    description: '24-hour accumulated daily precipitation rate (non-negative).',
  },
  {
    key: 'wind',
    channelIndex: null,
    label: 'Wind Speed & Vectors',
    shortLabel: 'Wind',
    unit: 'm/s',
    apiUnit: 'm/s',
    digits: 1,
    diffDigits: 2,
    palette: 'wind',
    description: '10m wind magnitude sqrt(u10² + v10²) with airflow-toward directional arrows.',
  },
  {
    key: 'tcwv',
    channelIndex: 5,
    label: 'Atmospheric Moisture',
    shortLabel: 'TCWV',
    unit: 'kg/m²',
    apiUnit: 'kg/m²',
    digits: 1,
    diffDigits: 2,
    palette: 'moisture',
    description: 'Total column water vapour integrated through the atmospheric column.',
  },
  {
    key: 'msl',
    channelIndex: 4,
    label: 'Mean Sea-Level Pressure',
    shortLabel: 'MSL',
    unit: 'hPa',
    apiUnit: 'Pa',
    digits: 1,
    diffDigits: 2,
    palette: 'pressure',
    description: 'Sea-level pressure converted from Pa to hectopascals (hPa).',
  },
  {
    key: 'u10',
    channelIndex: 2,
    label: 'Eastward Wind (u10)',
    shortLabel: 'u10',
    unit: 'm/s',
    apiUnit: 'm/s',
    digits: 2,
    diffDigits: 2,
    palette: 'wind',
    description: '10m zonal wind component (+ eastward, − westward).',
  },
  {
    key: 'v10',
    channelIndex: 3,
    label: 'Northward Wind (v10)',
    shortLabel: 'v10',
    unit: 'm/s',
    apiUnit: 'm/s',
    digits: 2,
    diffDigits: 2,
    palette: 'wind',
    description: '10m meridional wind component (+ northward, − southward).',
  },
];

export function getDisplayLayer(key: DisplayLayerKey): DisplayLayerMeta {
  return DISPLAY_LAYERS.find((l) => l.key === key) ?? DISPLAY_LAYERS[1];
}

// Pure presentation conversions (never mutate API payloads)
export function kelvinToCelsius(k: number): number {
  return k - 273.15;
}

export function pascalToHpa(pa: number): number {
  return pa / 100.0;
}

export function convertChannelValue(channelKey: DisplayLayerKey, rawValue: number, isDiff = false): number {
  if (channelKey === 't2m') {
    return isDiff ? rawValue : kelvinToCelsius(rawValue);
  }
  if (channelKey === 'msl') {
    return pascalToHpa(rawValue);
  }
  return rawValue;
}

export function windSpeedMs(u10: number, v10: number): number {
  return Math.hypot(u10, v10);
}

/**
 * Compute meteorological "airflow toward" bearing in degrees clockwise from North (0=N, 90=E, 180=S, 270=W).
 */
export function windDirectionTowardDeg(u10: number, v10: number): number {
  if (Math.abs(u10) < 1e-9 && Math.abs(v10) < 1e-9) return 0;
  return ((Math.atan2(u10, v10) * 180) / Math.PI + 360) % 360;
}

const COMPASS_POINTS = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'] as const;

export function windCompassPoint(deg: number): string {
  const norm = ((deg % 360) + 360) % 360;
  const idx = Math.round(norm / 45) % 8;
  return COMPASS_POINTS[idx];
}

export interface WindVectorPoint {
  latIdx: number;
  lonIdx: number;
  lat: number;
  lon: number;
  u10: number;
  v10: number;
  speedMs: number;
  bearingDeg: number;
  compass: string;
}

export function extractWindVectors(state3d: number[][][], stride = 3): WindVectorPoint[] {
  const pts: WindVectorPoint[] = [];
  for (let i = 1; i < 32; i += stride) {
    for (let j = 1; j < 36; j += stride) {
      const u10 = state3d[2][i][j];
      const v10 = state3d[3][i][j];
      const speedMs = windSpeedMs(u10, v10);
      const bearingDeg = windDirectionTowardDeg(u10, v10);
      pts.push({
        latIdx: i,
        lonIdx: j,
        lat: GRID_LAT[i],
        lon: GRID_LON[j],
        u10,
        v10,
        speedMs,
        bearingDeg,
        compass: windCompassPoint(bearingDeg),
      });
    }
  }
  return pts;
}

export function getStateFrameForDay(
  rollout: number[][][][],
  dayOffset: number,
  activeWindow?: SampleWindow | null,
): number[][][] | null {
  // dayOffset === -1 corresponds to D0 initialization input state (init_states[2])
  if (dayOffset === -1) {
    return activeWindow?.init_states?.[2] ?? null;
  }
  if (dayOffset >= 0 && dayOffset < rollout.length) {
    return rollout[dayOffset];
  }
  return rollout[0] ?? null;
}

export function extractDisplayGrid(
  state3d: number[][][],
  layerKey: DisplayLayerKey,
): number[][] {
  return Array.from({ length: 32 }, (_, i) =>
    Array.from({ length: 36 }, (_, j) => {
      if (layerKey === 'wind') {
        return windSpeedMs(state3d[2][i][j], state3d[3][i][j]);
      }
      const meta = getDisplayLayer(layerKey);
      const ch = meta.channelIndex ?? 1;
      return convertChannelValue(layerKey, state3d[ch][i][j], false);
    }),
  );
}

export function computeDifferenceGrid(pertDisplayGrid: number[][], primeDisplayGrid: number[][]): number[][] {
  return Array.from({ length: 32 }, (_, i) =>
    Array.from({ length: 36 }, (_, j) => pertDisplayGrid[i][j] - primeDisplayGrid[i][j]),
  );
}

export function computeSharedScale(
  gridA: number[][],
  gridB?: number[][] | null,
): { min: number; max: number } {
  let mn = Infinity;
  let mx = -Infinity;
  const scan = (g: number[][]) => {
    for (let i = 0; i < 32; i++) {
      for (let j = 0; j < 36; j++) {
        const v = g[i][j];
        if (v < mn) mn = v;
        if (v > mx) mx = v;
      }
    }
  };
  scan(gridA);
  if (gridB) scan(gridB);
  if (!Number.isFinite(mn) || !Number.isFinite(mx)) return { min: 0, max: 1 };
  if (Math.abs(mx - mn) < 1e-6) return { min: mn, max: mn + 1 };
  return { min: mn, max: mx };
}

export function computeSymmetricDivergingScale(diffGrid: number[][]): { min: number; max: number; extent: number } {
  let minD = Infinity;
  let maxD = -Infinity;
  for (let i = 0; i < 32; i++) {
    for (let j = 0; j < 36; j++) {
      const v = diffGrid[i][j];
      if (v < minD) minD = v;
      if (v > maxD) maxD = v;
    }
  }
  const extent = Math.max(Math.abs(minD), Math.abs(maxD), 1e-6);
  return { min: -extent, max: extent, extent };
}

export function findMatchingRegions(lat: number, lon: number): string[] {
  return REGION_BOXES.filter(
    ({ box: [la0, la1, lo0, lo1] }) => lat >= la0 && lat <= la1 && lon >= lo0 && lon <= lo1,
  ).map((r) => r.name);
}

export interface CellWeatherDetails {
  lat: number;
  lon: number;
  matchingRegions: string[];
  temperatureC: number;
  rainfallMmDay: number;
  windSpeedMs: number;
  windDirectionDeg: number;
  windCompassToward: string;
  u10Ms: number;
  v10Ms: number;
  pressureHpa: number;
  moistureKgM2: number;
  deltas?: {
    temperatureC: number;
    rainfallMmDay: number;
    windSpeedMs: number;
    pressureHpa: number;
    moistureKgM2: number;
  };
}

export function extractCellWeatherDetails(
  activeState3d: number[][][],
  cell: GridCellSelection,
  baselineState3d?: number[][][] | null,
): CellWeatherDetails {
  const { latIdx: i, lonIdx: j, lat, lon } = cell;
  const u10 = activeState3d[2][i][j];
  const v10 = activeState3d[3][i][j];
  const speed = windSpeedMs(u10, v10);
  const deg = windDirectionTowardDeg(u10, v10);
  const temperatureC = kelvinToCelsius(activeState3d[0][i][j]);
  const rainfallMmDay = activeState3d[1][i][j];
  const pressureHpa = pascalToHpa(activeState3d[4][i][j]);
  const moistureKgM2 = activeState3d[5][i][j];

  let deltas: CellWeatherDetails['deltas'];
  if (baselineState3d) {
    const bu = baselineState3d[2][i][j];
    const bv = baselineState3d[3][i][j];
    deltas = {
      temperatureC: temperatureC - kelvinToCelsius(baselineState3d[0][i][j]),
      rainfallMmDay: rainfallMmDay - baselineState3d[1][i][j],
      windSpeedMs: speed - windSpeedMs(bu, bv),
      pressureHpa: pressureHpa - pascalToHpa(baselineState3d[4][i][j]),
      moistureKgM2: moistureKgM2 - baselineState3d[5][i][j],
    };
  }

  return {
    lat,
    lon,
    matchingRegions: findMatchingRegions(lat, lon),
    temperatureC,
    rainfallMmDay,
    windSpeedMs: speed,
    windDirectionDeg: deg,
    windCompassToward: windCompassPoint(deg),
    u10Ms: u10,
    v10Ms: v10,
    pressureHpa,
    moistureKgM2,
    deltas,
  };
}

export interface OverviewAtmosphericSummary {
  scopeLabel: string;
  aggregationKind: 'grid_mean' | 'region_mean' | 'selected_cell';
  cellCount: number;
  temperatureC: number;
  temperatureMaxC: number;
  rainfallMmDay: number;
  rainfallMaxMmDay: number;
  heavyRainCells: number;
  windSpeedMs: number;
  windMaxMs: number;
  windDirectionDeg: number;
  windCompassToward: string;
  moistureKgM2: number;
  pressureHpa: number;
}

export function computeOverviewAtmosphericSummary(
  state3d: number[][][],
  selectedRegionName?: string | null,
  selectedCell?: GridCellSelection | null,
): OverviewAtmosphericSummary {
  if (selectedCell) {
    const details = extractCellWeatherDetails(state3d, selectedCell);
    return {
      scopeLabel: `Cell ${selectedCell.lat.toFixed(1)}°N, ${selectedCell.lon.toFixed(1)}°E`,
      aggregationKind: 'selected_cell',
      cellCount: 1,
      temperatureC: details.temperatureC,
      temperatureMaxC: details.temperatureC,
      rainfallMmDay: details.rainfallMmDay,
      rainfallMaxMmDay: details.rainfallMmDay,
      heavyRainCells: details.rainfallMmDay >= 10 ? 1 : 0,
      windSpeedMs: details.windSpeedMs,
      windMaxMs: details.windSpeedMs,
      windDirectionDeg: details.windDirectionDeg,
      windCompassToward: details.windCompassToward,
      moistureKgM2: details.moistureKgM2,
      pressureHpa: details.pressureHpa,
    };
  }

  const regionObj = selectedRegionName
    ? REGION_BOXES.find((r) => r.name === selectedRegionName)
    : undefined;

  let sumT = 0;
  let maxT = -Infinity;
  let sumTp = 0;
  let maxTp = -Infinity;
  let heavy = 0;
  let sumW = 0;
  let maxW = 0;
  let sumU = 0;
  let sumV = 0;
  let sumMsl = 0;
  let sumTcwv = 0;
  let count = 0;

  for (let i = 0; i < 32; i++) {
    if (regionObj && (GRID_LAT[i] < regionObj.box[0] || GRID_LAT[i] > regionObj.box[1])) continue;
    for (let j = 0; j < 36; j++) {
      if (regionObj && (GRID_LON[j] < regionObj.box[2] || GRID_LON[j] > regionObj.box[3])) continue;
      const tC = kelvinToCelsius(state3d[0][i][j]);
      const tp = state3d[1][i][j];
      const u = state3d[2][i][j];
      const v = state3d[3][i][j];
      const w = windSpeedMs(u, v);
      const mslHpa = pascalToHpa(state3d[4][i][j]);
      const tcwv = state3d[5][i][j];

      sumT += tC;
      if (tC > maxT) maxT = tC;
      sumTp += tp;
      if (tp > maxTp) maxTp = tp;
      if (tp >= 10) heavy++;
      sumW += w;
      if (w > maxW) maxW = w;
      sumU += u;
      sumV += v;
      sumMsl += mslHpa;
      sumTcwv += tcwv;
      count++;
    }
  }

  const denom = Math.max(count, 1);
  const meanU = sumU / denom;
  const meanV = sumV / denom;
  const deg = windDirectionTowardDeg(meanU, meanV);

  return {
    scopeLabel: regionObj ? `${regionObj.name} Mean (${count} cells)` : 'India 32×36 Grid Mean',
    aggregationKind: regionObj ? 'region_mean' : 'grid_mean',
    cellCount: count,
    temperatureC: sumT / denom,
    temperatureMaxC: maxT,
    rainfallMmDay: sumTp / denom,
    rainfallMaxMmDay: maxTp,
    heavyRainCells: heavy,
    windSpeedMs: sumW / denom,
    windMaxMs: maxW,
    windDirectionDeg: deg,
    windCompassToward: windCompassPoint(deg),
    moistureKgM2: sumTcwv / denom,
    pressureHpa: sumMsl / denom,
  };
}

export function interpretRainCategory(mmDay: number): string {
  if (mmDay >= 10) return 'Heavy rain regime (>=10 mm/day threshold)';
  if (mmDay >= 2.5) return 'Moderate active rain';
  if (mmDay >= 0.3) return 'Light scattered rain';
  return 'Minimal/dry average';
}

export function interpretWindCategory(ms: number): string {
  if (ms >= 10) return 'Strong low-level jet (>=10 m/s)';
  if (ms >= 5) return 'Moderate monsoon flow';
  return 'Light surface breeze';
}

export function convertIndicatorDeltaLabel(r: RegionalIndicator): {
  deltaT2mC: number;
  normalT2mC: number;
  perturbedT2mC: number;
} {
  return {
    deltaT2mC: r.deltaT2m, // 1 K difference == 1 degC difference
    normalT2mC: r.normalMeanT2mC,
    perturbedT2mC: r.perturbedMeanT2mC,
  };
}
