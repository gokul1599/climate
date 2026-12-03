import {
  DATASET_LAT,
  DATASET_LON,
  GRID_BOUNDS,
  LAND_SEA_MASK,
  OROGRAPHY_M,
} from '../data/gridMetadata';
import { INDIAN_LOCATIONS, OfflineLocationRecord } from '../data/indianLocations';
import { CellWeatherDetails, extractCellWeatherDetails } from './climateDisplay';
import { ParsedLocationMatch } from './locationParser';

export const LAND_DOMINANT_LSM = 0.5;
export const VALID_LAND_OR_COASTAL_LSM = 0.2;
const MAX_COASTAL_SEARCH_KM = 180;

export type MappingConfidence =
  | 'High'
  | 'Coastal Grid'
  | 'Coastal Adjusted'
  | 'Moderate'
  | 'Maritime Cell'
  | 'Outside Model Domain';

export interface MappedLocationCell {
  key: string;
  canonicalName: string;
  state: string;
  role: ParsedLocationMatch['role'];
  matchedText: string;
  correctedFrom?: string;
  isCoordinateQuery?: boolean;
  requestedLat: number;
  requestedLon: number;
  inSupportedRegion: boolean;
  latIdx: number;
  lonIdx: number;
  cellLat: number;
  cellLon: number;
  distanceKm: number;
  landSeaMask: number;
  orographyM: number;
  cellKind: 'land' | 'coastal' | 'ocean' | 'outside';
  usedNearestLandFallback: boolean;
  confidence: MappingConfidence;
  mappingNote: string;
  nearestSupportedCity?: string;
  sharedCellWith?: string[];
}

export interface LocationWeatherSnapshot {
  mapping: MappedLocationCell;
  weather: CellWeatherDetails | null;
}

export interface MultiLocationComparisonSummary {
  locationCount: number;
  validLocationCount: number;
  rainiest?: { name: string; value: number };
  driest?: { name: string; value: number };
  warmest?: { name: string; value: number };
  coolest?: { name: string; value: number };
  windiest?: { name: string; value: number; compass: string };
  moistest?: { name: string; value: number };
  rainfallSpreadMmDay?: number;
  temperatureSpreadC?: number;
  windSpreadMs?: number;
  moistureSpreadKgM2?: number;
  highlights: string[];
}

export function haversineKm(lat1: number, lon1: number, lat2: number, lon2: number): number {
  const toRad = (deg: number) => (deg * Math.PI) / 180;
  const rEarth = 6371.0;
  const dLat = toRad(lat2 - lat1);
  const dLon = toRad(lon2 - lon1);
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLon / 2) ** 2;
  return 2 * rEarth * Math.asin(Math.min(1, Math.sqrt(a)));
}

export function isWithinModelDomain(lat: number, lon: number): boolean {
  return (
    Number.isFinite(lat) &&
    Number.isFinite(lon) &&
    lat >= GRID_BOUNDS.latMin &&
    lat <= GRID_BOUNDS.latMax &&
    lon >= GRID_BOUNDS.lonMin &&
    lon <= GRID_BOUNDS.lonMax
  );
}

export function findNearestSupportedLocation(lat: number, lon: number): {
  record: OfflineLocationRecord;
  distanceKm: number;
} {
  let bestRec = INDIAN_LOCATIONS[0];
  let bestDist = Infinity;
  for (const rec of INDIAN_LOCATIONS) {
    const d = haversineKm(lat, lon, rec.lat, rec.lon);
    if (d < bestDist) {
      bestDist = d;
      bestRec = rec;
    }
  }
  return { record: bestRec, distanceKm: bestDist };
}

const mappingCache = new Map<string, Omit<MappedLocationCell, 'key' | 'role' | 'matchedText' | 'correctedFrom' | 'isCoordinateQuery' | 'sharedCellWith'>>();

export function clearMappingCache(): void {
  mappingCache.clear();
}

export function mapCoordinatesToGridCell(
  lat: number,
  lon: number,
  canonicalName: string,
  state: string,
): Omit<MappedLocationCell, 'key' | 'role' | 'matchedText' | 'correctedFrom' | 'isCoordinateQuery' | 'sharedCellWith'> {
  const cacheKey = `${lat.toFixed(4)},${lon.toFixed(4)}|${canonicalName}|${state}`;
  const cached = mappingCache.get(cacheKey);
  if (cached) return cached;

  if (!isWithinModelDomain(lat, lon)) {
    const nearest = findNearestSupportedLocation(lat, lon);
    const out: Omit<MappedLocationCell, 'key' | 'role' | 'matchedText' | 'correctedFrom' | 'isCoordinateQuery' | 'sharedCellWith'> = {
      canonicalName,
      state,
      requestedLat: lat,
      requestedLon: lon,
      inSupportedRegion: false,
      latIdx: -1,
      lonIdx: -1,
      cellLat: NaN,
      cellLon: NaN,
      distanceKm: nearest.distanceKm,
      landSeaMask: 0,
      orographyM: 0,
      cellKind: 'outside',
      usedNearestLandFallback: false,
      confidence: 'Outside Model Domain',
      mappingNote: `Coordinates (${lat.toFixed(2)}°, ${lon.toFixed(2)}°) lie outside the supported India monsoon grid (${GRID_BOUNDS.latMin}–${GRID_BOUNDS.latMax}°N, ${GRID_BOUNDS.lonMin}–${GRID_BOUNDS.lonMax}°E). Nearest supported city: ${nearest.record.canonicalName} (~${Math.round(nearest.distanceKm)} km).`,
      nearestSupportedCity: nearest.record.canonicalName,
    };
    mappingCache.set(cacheKey, out);
    return out;
  }

  // Exact minimum-distance search across actual DATASET_LAT x DATASET_LON coordinates
  let bestI = 0;
  let bestJ = 0;
  let bestDist = Infinity;
  for (let i = 0; i < GRID_BOUNDS.rows; i++) {
    for (let j = 0; j < GRID_BOUNDS.cols; j++) {
      const d = haversineKm(lat, lon, DATASET_LAT[i], DATASET_LON[j]);
      if (d < bestDist) {
        bestDist = d;
        bestI = i;
        bestJ = j;
      }
    }
  }

  let selI = bestI;
  let selJ = bestJ;
  let selDist = bestDist;
  const rawLsm = LAND_SEA_MASK[bestI][bestJ];
  let usedNearestLandFallback = false;

  // Avoid mapping onto pure ocean cells when a nearby land/coastal cell exists
  if (rawLsm < VALID_LAND_OR_COASTAL_LSM) {
    let landI = -1;
    let landJ = -1;
    let bestScore = Infinity;
    let bestLandDist = Infinity;

    for (let i = 0; i < GRID_BOUNDS.rows; i++) {
      for (let j = 0; j < GRID_BOUNDS.cols; j++) {
        const lsm = LAND_SEA_MASK[i][j];
        if (lsm < VALID_LAND_OR_COASTAL_LSM) continue;
        const d = haversineKm(lat, lon, DATASET_LAT[i], DATASET_LON[j]);
        if (d > MAX_COASTAL_SEARCH_KM) continue;
        // Prefer closer valid cell; gently favor land-dominant (>=0.5) over borderline coastal when distances are close
        const score = d + (lsm >= LAND_DOMINANT_LSM ? 0 : 12);
        if (score < bestScore) {
          bestScore = score;
          bestLandDist = d;
          landI = i;
          landJ = j;
        }
      }
    }

    if (landI >= 0 && landJ >= 0) {
      selI = landI;
      selJ = landJ;
      selDist = bestLandDist;
      usedNearestLandFallback = true;
    }
  }

  const finalLsm = LAND_SEA_MASK[selI][selJ];
  const finalOrog = OROGRAPHY_M[selI][selJ];
  const cellLat = DATASET_LAT[selI];
  const cellLon = DATASET_LON[selJ];

  let cellKind: MappedLocationCell['cellKind'];
  let confidence: MappingConfidence;
  let mappingNote: string;

  if (finalLsm >= LAND_DOMINANT_LSM) {
    cellKind = 'land';
    confidence = usedNearestLandFallback
      ? 'Coastal Adjusted'
      : selDist <= 85
        ? 'High'
        : 'Moderate';
    mappingNote = usedNearestLandFallback
      ? `Adjusted from offshore nearest cell to nearest valid land cell (${cellLat.toFixed(1)}°N, ${cellLon.toFixed(1)}°E, ${selDist.toFixed(0)} km, LSM ${(finalLsm * 100).toFixed(0)}%). Represents a ~1°×1° regional box (~111 km).`
      : `Mapped to inland grid cell (${cellLat.toFixed(1)}°N, ${cellLon.toFixed(1)}°E, ${selDist.toFixed(0)} km away, LSM ${(finalLsm * 100).toFixed(0)}%). Represents a ~1°×1° regional area, not street-level weather.`;
  } else if (finalLsm >= VALID_LAND_OR_COASTAL_LSM) {
    cellKind = 'coastal';
    confidence = usedNearestLandFallback ? 'Coastal Adjusted' : 'Coastal Grid';
    mappingNote = `Mapped to 1°×1° coastal cell (${cellLat.toFixed(1)}°N, ${cellLon.toFixed(1)}°E, ${selDist.toFixed(0)} km away, ${(finalLsm * 100).toFixed(0)}% land / ${(100 - finalLsm * 100).toFixed(0)}% sea). Coastal marine influence is averaged inside this grid box.`;
  } else {
    cellKind = 'ocean';
    confidence = 'Maritime Cell';
    mappingNote = `Ocean/island grid cell (${cellLat.toFixed(1)}°N, ${cellLon.toFixed(1)}°E, ${(finalLsm * 100).toFixed(0)}% land mask) with no mainland land cell within ${MAX_COASTAL_SEARCH_KM} km.`;
  }

  const mapped = {
    canonicalName,
    state,
    requestedLat: lat,
    requestedLon: lon,
    inSupportedRegion: true,
    latIdx: selI,
    lonIdx: selJ,
    cellLat,
    cellLon,
    distanceKm: selDist,
    landSeaMask: finalLsm,
    orographyM: finalOrog,
    cellKind,
    usedNearestLandFallback,
    confidence,
    mappingNote,
  };
  mappingCache.set(cacheKey, mapped);
  return mapped;
}

export function mapParsedLocations(matches: ParsedLocationMatch[]): MappedLocationCell[] {
  const mapped: MappedLocationCell[] = matches.map((m) => {
    const core = mapCoordinatesToGridCell(m.lat, m.lon, m.label, m.state);
    return {
      ...core,
      key: m.key,
      role: m.role,
      matchedText: m.matchedText,
      correctedFrom: m.correctedFrom,
      isCoordinateQuery: m.isCoordinateQuery,
    };
  });

  // Identify when multiple queried cities map to the same 1x1 climate grid cell
  for (let i = 0; i < mapped.length; i++) {
    const a = mapped[i];
    if (!a.inSupportedRegion) continue;
    const peers = mapped
      .filter((b, j) => j !== i && b.inSupportedRegion && b.latIdx === a.latIdx && b.lonIdx === a.lonIdx)
      .map((b) => b.canonicalName);
    if (peers.length > 0) {
      a.sharedCellWith = peers;
    }
  }
  return mapped;
}

export function buildLocationWeatherSnapshots(
  mappedLocations: MappedLocationCell[],
  activeState3d: number[][][] | null,
  baselineState3d?: number[][][] | null,
): LocationWeatherSnapshot[] {
  return mappedLocations.map((loc) => {
    if (!loc.inSupportedRegion || !activeState3d) {
      return { mapping: loc, weather: null };
    }
    const weather = extractCellWeatherDetails(
      activeState3d,
      {
        latIdx: loc.latIdx,
        lonIdx: loc.lonIdx,
        lat: loc.cellLat,
        lon: loc.cellLon,
      },
      baselineState3d,
    );
    return { mapping: loc, weather };
  });
}

export function compareLocationSnapshots(
  snapshots: LocationWeatherSnapshot[],
): MultiLocationComparisonSummary | null {
  const valid = snapshots.filter((s) => s.mapping.inSupportedRegion && s.weather !== null);
  if (valid.length < 2) return null;

  const sortedRain = [...valid].sort((a, b) => b.weather!.rainfallMmDay - a.weather!.rainfallMmDay);
  const sortedTemp = [...valid].sort((a, b) => b.weather!.temperatureC - a.weather!.temperatureC);
  const sortedWind = [...valid].sort((a, b) => b.weather!.windSpeedMs - a.weather!.windSpeedMs);
  const sortedMoist = [...valid].sort((a, b) => b.weather!.moistureKgM2 - a.weather!.moistureKgM2);

  const rainMax = sortedRain[0];
  const rainMin = sortedRain[sortedRain.length - 1];
  const tempMax = sortedTemp[0];
  const tempMin = sortedTemp[sortedTemp.length - 1];
  const windMax = sortedWind[0];
  const windMin = sortedWind[sortedWind.length - 1];
  const moistMax = sortedMoist[0];
  const moistMin = sortedMoist[sortedMoist.length - 1];

  const rainSpread = rainMax.weather!.rainfallMmDay - rainMin.weather!.rainfallMmDay;
  const tempSpread = tempMax.weather!.temperatureC - tempMin.weather!.temperatureC;
  const windSpread = windMax.weather!.windSpeedMs - windMin.weather!.windSpeedMs;
  const moistSpread = moistMax.weather!.moistureKgM2 - moistMin.weather!.moistureKgM2;

  const highlights: string[] = [];

  if (rainSpread < 0.05) {
    highlights.push(
      `Simulated rainfall is nearly identical across ${valid.map((v) => v.mapping.canonicalName).join(' and ')} (${rainMax.weather!.rainfallMmDay.toFixed(2)} mm/day).`,
    );
  } else {
    highlights.push(
      `${rainMax.mapping.canonicalName} shows the highest simulated rainfall (${rainMax.weather!.rainfallMmDay.toFixed(2)} mm/day), +${rainSpread.toFixed(2)} mm/day above ${rainMin.mapping.canonicalName} (${rainMin.weather!.rainfallMmDay.toFixed(2)} mm/day).`,
    );
  }

  if (tempSpread < 0.1) {
    highlights.push(
      `Simulated 2m temperatures are closely aligned (~${tempMax.weather!.temperatureC.toFixed(1)} °C).`,
    );
  } else {
    highlights.push(
      `${tempMax.mapping.canonicalName} is warmer (${tempMax.weather!.temperatureC.toFixed(1)} °C vs ${tempMin.mapping.canonicalName} at ${tempMin.weather!.temperatureC.toFixed(1)} °C, Δ ${tempSpread.toFixed(1)} °C).`,
    );
  }

  highlights.push(
    `Strongest simulated 10m winds appear at ${windMax.mapping.canonicalName} (${windMax.weather!.windSpeedMs.toFixed(1)} m/s toward ${windMax.weather!.windCompassToward}) vs ${windMin.mapping.canonicalName} (${windMin.weather!.windSpeedMs.toFixed(1)} m/s).`,
  );

  highlights.push(
    `Atmospheric moisture (TCWV) peaks at ${moistMax.mapping.canonicalName} (${moistMax.weather!.moistureKgM2.toFixed(1)} kg/m², Δ ${moistSpread.toFixed(1)} kg/m² vs ${moistMin.mapping.canonicalName}).`,
  );

  return {
    locationCount: snapshots.length,
    validLocationCount: valid.length,
    rainiest: { name: rainMax.mapping.canonicalName, value: rainMax.weather!.rainfallMmDay },
    driest: { name: rainMin.mapping.canonicalName, value: rainMin.weather!.rainfallMmDay },
    warmest: { name: tempMax.mapping.canonicalName, value: tempMax.weather!.temperatureC },
    coolest: { name: tempMin.mapping.canonicalName, value: tempMin.weather!.temperatureC },
    windiest: {
      name: windMax.mapping.canonicalName,
      value: windMax.weather!.windSpeedMs,
      compass: windMax.weather!.windCompassToward,
    },
    moistest: { name: moistMax.mapping.canonicalName, value: moistMax.weather!.moistureKgM2 },
    rainfallSpreadMmDay: rainSpread,
    temperatureSpreadC: tempSpread,
    windSpreadMs: windSpread,
    moistureSpreadKgM2: moistSpread,
    highlights,
  };
}
