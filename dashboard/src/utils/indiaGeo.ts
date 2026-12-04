import {
  geoBounds,
  geoCentroid,
  geoConicConformal,
  geoContains,
  geoGraticule,
  geoPath,
  GeoProjection,
} from 'd3-geo';
import type { Feature, FeatureCollection, Geometry, MultiLineString, Polygon } from 'geojson';
import * as topojson from 'topojson-client';
import type { Topology } from 'topojson-specification';
import {
  DATASET_LAT,
  DATASET_LON,
  GRID_BOUNDS,
  LAND_SEA_MASK,
  OROGRAPHY_M,
} from '../data/gridMetadata';
import rawIndiaTopo from '../data/indiaStatesTopo.json';
import rawSriLankaTopo from '../data/sriLankaContext.json';

export interface IndiaGeoAttribution {
  name: string;
  version: string;
  sourceUrl: string;
  license: string;
  projectionName: string;
  standardParallels: [number, number];
  centralMeridian: number;
  crs: string;
  statesCount: number;
  unionTerritoriesCount: number;
  notes: string;
}

export const INDIA_GEO_ATTRIBUTION: IndiaGeoAttribution = {
  name: 'India States & Union Territories (Post-2019 28 States + 8 UTs) + Natural Earth Sri Lanka Context',
  version: 'datameet/maps (States/Admin2.shp, WGS84) & Natural Earth 1:50m (world-atlas@2)',
  sourceUrl: 'https://github.com/datameet/maps',
  license:
    'India State and Union Territory boundaries by DataMeet India community (CC BY 4.0); Natural Earth 50m Sri Lanka context (Public Domain)',
  projectionName: 'Lambert Conformal Conic (Survey of India / regional EPSG:7755 convention)',
  standardParallels: [12, 30],
  centralMeridian: 82.5,
  crs: 'WGS84 (EPSG:4326) -> Conic Conformal planar SVG',
  statesCount: 28,
  unionTerritoriesCount: 8,
  notes:
    'Converted from DataMeet Admin2 shapefile (CC BY 4.0) to lossless quantized TopoJSON (0.0025 deg grid, junction-preserving arcs); island territories (Lakshadweep 21 atoll polygons, Andaman & Nicobar 182 island polygons) preserve clockwise exterior winding for d3-geo spherical correctness.',
};

interface RawStateProps {
  st_nm: string;
  st_code: string;
  is_ut: boolean;
}

export interface IndiaStateFeature {
  name: string;
  code: string;
  abbr: string;
  isUT: boolean;
  pathD: string;
  labelXY: [number, number] | null;
  showDefaultLabel: boolean;
  boundsLonLat: [[number, number], [number, number]];
  centroidLonLat: [number, number];
  feature: Feature<Geometry, RawStateProps>;
  overlappingCellKeys: Set<string>;
  coveringTotalCells: number;
  coveringLandCells: number;
}

export interface ProjectedGridCell {
  i: number;
  j: number;
  key: string;
  lat: number;
  lon: number;
  lsm: number;
  orogM: number;
  inIndiaTerritory: boolean;
  primaryStateName: string | null;
  pathD: string;
  centerXY: [number, number];
  lankaInsetPathD: string | null;
  lakshadweepInsetPathD: string | null;
  andamanInsetPathD: string | null;
}

export interface GraticuleTick {
  axis: 'lat' | 'lon';
  value: number;
  label: string;
  x: number;
  y: number;
}

export const SVG_VIEWBOX = {
  width: 740,
  height: 650,
} as const;

export const LAKSHADWEEP_INSET_BOX = {
  width: 148,
  height: 158,
  bounds: { lonMin: 71.5, lonMax: 74.2, latMin: 7.8, latMax: 12.2 },
} as const;

export const ANDAMAN_INSET_BOX = {
  width: 148,
  height: 210,
  bounds: { lonMin: 91.6, lonMax: 94.5, latMin: 6.3, latMax: 14.0 },
} as const;

const STATE_ABBR: Record<string, string> = {
  'Andhra Pradesh': 'AP',
  'Arunachal Pradesh': 'AR',
  Assam: 'AS',
  Bihar: 'BR',
  Chhattisgarh: 'CG',
  Goa: 'GA',
  Gujarat: 'GJ',
  Haryana: 'HR',
  'Himachal Pradesh': 'HP',
  Jharkhand: 'JH',
  Karnataka: 'KA',
  Kerala: 'KL',
  'Madhya Pradesh': 'MP',
  Maharashtra: 'MH',
  Manipur: 'MN',
  Meghalaya: 'ML',
  Mizoram: 'MZ',
  Nagaland: 'NL',
  Odisha: 'OD',
  Punjab: 'PB',
  Rajasthan: 'RJ',
  Sikkim: 'SK',
  'Tamil Nadu': 'TN',
  Telangana: 'TG',
  Tripura: 'TR',
  'Uttar Pradesh': 'UP',
  Uttarakhand: 'UK',
  'West Bengal': 'WB',
  'Andaman and Nicobar Islands': 'AN',
  Chandigarh: 'CH',
  'Dadra and Nagar Haveli and Daman and Diu': 'DN',
  Delhi: 'DL',
  'Jammu and Kashmir': 'JK',
  Ladakh: 'LA',
  Lakshadweep: 'LD',
  Puducherry: 'PY',
};

const COMPACT_NO_DEFAULT_LABEL = new Set([
  'Chandigarh',
  'Dadra and Nagar Haveli and Daman and Diu',
  'Delhi',
  'Goa',
  'Lakshadweep',
  'Puducherry',
  'Andaman and Nicobar Islands',
  'Sikkim',
  'Tripura',
]);

function makeRectPerimeterPolygon(
  lonMin: number,
  lonMax: number,
  latMin: number,
  latMax: number,
  step = 1,
): Feature<Polygon> {
  const ring: [number, number][] = [];
  for (let lon = lonMin; lon <= lonMax; lon += step) ring.push([lon, latMin]);
  for (let lat = latMin; lat <= latMax; lat += step) ring.push([lonMax, lat]);
  for (let lon = lonMax; lon >= lonMin; lon -= step) ring.push([lon, latMax]);
  for (let lat = latMax; lat >= latMin; lat -= step) ring.push([lonMin, lat]);
  ring.push([lonMin, latMin]);
  // Clockwise exterior winding matches d3-geo spherical polygon convention
  ring.reverse();
  return {
    type: 'Feature',
    properties: {},
    geometry: {
      type: 'Polygon',
      coordinates: [ring],
    },
  };
}

const indiaTopology = rawIndiaTopo as unknown as Topology;
const statesObj = indiaTopology.objects.states as unknown as Parameters<typeof topojson.feature>[1];
const statesCollection = topojson.feature(
  indiaTopology,
  statesObj,
) as unknown as FeatureCollection<Geometry, RawStateProps>;

const lankaTopology = rawSriLankaTopo as unknown as Topology;
const lankaCollection = topojson.feature(
  lankaTopology,
  lankaTopology.objects.country as unknown as Parameters<typeof topojson.feature>[1],
) as unknown as FeatureCollection<Geometry>;

const MODEL_DOMAIN_FEATURE = makeRectPerimeterPolygon(
  GRID_BOUNDS.lonMin,
  GRID_BOUNDS.lonMax,
  GRID_BOUNDS.latMin,
  GRID_BOUNDS.latMax,
  1,
);

const LAKSHADWEEP_FIT_FEATURE = makeRectPerimeterPolygon(
  LAKSHADWEEP_INSET_BOX.bounds.lonMin,
  LAKSHADWEEP_INSET_BOX.bounds.lonMax,
  LAKSHADWEEP_INSET_BOX.bounds.latMin,
  LAKSHADWEEP_INSET_BOX.bounds.latMax,
  0.5,
);

const ANDAMAN_FIT_FEATURE = makeRectPerimeterPolygon(
  ANDAMAN_INSET_BOX.bounds.lonMin,
  ANDAMAN_INSET_BOX.bounds.lonMax,
  ANDAMAN_INSET_BOX.bounds.latMin,
  ANDAMAN_INSET_BOX.bounds.latMax,
  0.5,
);

/**
 * Primary Survey-of-India regional Lambert Conformal Conic projection.
 * Standard parallels [12°N, 30°N], central meridian 82.5°E (IST meridian).
 */
export const INDIA_PROJECTION: GeoProjection = geoConicConformal()
  .parallels([12, 30])
  .rotate([-82.5, 0])
  .fitExtent(
    [
      [34, 18],
      [SVG_VIEWBOX.width - 18, SVG_VIEWBOX.height - 26],
    ],
    MODEL_DOMAIN_FEATURE,
  );

export const LAKSHADWEEP_PROJECTION: GeoProjection = geoConicConformal()
  .parallels([9, 11])
  .rotate([-72.8, 0])
  .fitExtent(
    [
      [8, 8],
      [LAKSHADWEEP_INSET_BOX.width - 8, LAKSHADWEEP_INSET_BOX.height - 8],
    ],
    LAKSHADWEEP_FIT_FEATURE,
  );

export const ANDAMAN_PROJECTION: GeoProjection = geoConicConformal()
  .parallels([8, 12])
  .rotate([-93.1, 0])
  .fitExtent(
    [
      [8, 8],
      [ANDAMAN_INSET_BOX.width - 8, ANDAMAN_INSET_BOX.height - 8],
    ],
    ANDAMAN_FIT_FEATURE,
  );

const mainPathGen = geoPath(INDIA_PROJECTION);
const lakshadweepPathGen = geoPath(LAKSHADWEEP_PROJECTION);
const andamanPathGen = geoPath(ANDAMAN_PROJECTION);

export function projectPoint(lon: number, lat: number): [number, number] | null {
  return INDIA_PROJECTION([lon, lat]) ?? null;
}

export function projectLakshadweepPoint(lon: number, lat: number): [number, number] | null {
  return LAKSHADWEEP_PROJECTION([lon, lat]) ?? null;
}

export function projectAndamanPoint(lon: number, lat: number): [number, number] | null {
  return ANDAMAN_PROJECTION([lon, lat]) ?? null;
}

export function projectGeoBoxPath(
  latMin: number,
  latMax: number,
  lonMin: number,
  lonMax: number,
): string {
  const poly = makeRectPerimeterPolygon(lonMin, lonMax, latMin, latMax, 0.5);
  return mainPathGen(poly) ?? '';
}

function buildCurvilinearCellPath(
  projection: GeoProjection,
  lonMin: number,
  lonMax: number,
  latMin: number,
  latMax: number,
): string | null {
  const lonMid = (lonMin + lonMax) * 0.5;
  const ring: [number, number][] = [
    [lonMin, latMin],
    [lonMid, latMin],
    [lonMax, latMin],
    [lonMax, latMax],
    [lonMid, latMax],
    [lonMin, latMax],
  ];
  const projected = ring.map((pt) => projection(pt));
  if (projected.some((p) => !p || !Number.isFinite(p[0]) || !Number.isFinite(p[1]))) {
    return null;
  }
  const cmds = projected.map((p, idx) => `${idx === 0 ? 'M' : 'L'}${p![0].toFixed(2)},${p![1].toFixed(2)}`);
  return `${cmds.join(' ')} Z`;
}

export const MODEL_DOMAIN_BORDER_D: string = mainPathGen(MODEL_DOMAIN_FEATURE) ?? '';

export const SRI_LANKA_PATH_D: string = mainPathGen(lankaCollection) ?? '';

const graticuleGen = geoGraticule()
  .extent([
    [GRID_BOUNDS.lonMin, GRID_BOUNDS.latMin],
    [GRID_BOUNDS.lonMax, GRID_BOUNDS.latMax],
  ])
  .step([5, 5]);

export const GRATICULE_PATH_D: string = mainPathGen(graticuleGen()) ?? '';

export const GRATICULE_TICKS: GraticuleTick[] = (() => {
  const ticks: GraticuleTick[] = [];
  for (const lat of [10, 15, 20, 25, 30, 35]) {
    const pt = INDIA_PROJECTION([GRID_BOUNDS.lonMin, lat]);
    if (pt) ticks.push({ axis: 'lat', value: lat, label: `${lat}°N`, x: pt[0], y: pt[1] });
  }
  for (const lon of [70, 75, 80, 85, 90, 95, 100]) {
    const pt = INDIA_PROJECTION([lon, GRID_BOUNDS.latMin]);
    if (pt) ticks.push({ axis: 'lon', value: lon, label: `${lon}°E`, x: pt[0], y: pt[1] });
  }
  return ticks;
})();

// Topological shared meshes: zero duplicate/overlapping borders
const outerBoundaryGeom = topojson.mesh(
  indiaTopology,
  statesObj as never,
  (a, b) => a === b,
) as MultiLineString;

const stateInternalMeshGeom = topojson.mesh(
  indiaTopology,
  statesObj as never,
  (a, b) => {
    if (a === b) return false;
    const ap = (a as unknown as { properties?: RawStateProps }).properties;
    const bp = (b as unknown as { properties?: RawStateProps }).properties;
    return !(ap?.is_ut || bp?.is_ut);
  },
) as MultiLineString;

const utInternalMeshGeom = topojson.mesh(
  indiaTopology,
  statesObj as never,
  (a, b) => {
    if (a === b) return false;
    const ap = (a as unknown as { properties?: RawStateProps }).properties;
    const bp = (b as unknown as { properties?: RawStateProps }).properties;
    return Boolean(ap?.is_ut || bp?.is_ut);
  },
) as MultiLineString;

export const INDIA_OUTER_BORDER_D: string = mainPathGen(outerBoundaryGeom) ?? '';
export const INDIA_STATE_BORDERS_D: string = mainPathGen(stateInternalMeshGeom) ?? '';
export const INDIA_UT_BORDERS_D: string = mainPathGen(utInternalMeshGeom) ?? '';

export const LAKSHADWEEP_INSET_STATE_D: string = (() => {
  const f = statesCollection.features.find((x) => x.properties.st_nm === 'Lakshadweep');
  return f ? lakshadweepPathGen(f) ?? '' : '';
})();

export const ANDAMAN_INSET_STATE_D: string = (() => {
  const f = statesCollection.features.find((x) => x.properties.st_nm === 'Andaman and Nicobar Islands');
  return f ? andamanPathGen(f) ?? '' : '';
})();

// Precompute State features and match intersecting 1°x1° cells cleanly
export const INDIA_STATES: IndiaStateFeature[] = statesCollection.features.map((feat) => {
  const name = feat.properties.st_nm;
  const code = feat.properties.st_code;
  const isUT = Boolean(feat.properties.is_ut);
  const pathD = mainPathGen(feat) ?? '';
  const centroidLonLat = geoCentroid(feat) as [number, number];
  const boundsLonLat = geoBounds(feat) as [[number, number], [number, number]];
  const projectedCenter = INDIA_PROJECTION(centroidLonLat);
  const labelXY: [number, number] | null =
    projectedCenter && Number.isFinite(projectedCenter[0]) && Number.isFinite(projectedCenter[1])
      ? [projectedCenter[0], projectedCenter[1]]
      : null;

  return {
    name,
    code,
    abbr: STATE_ABBR[name] ?? name.slice(0, 2).toUpperCase(),
    isUT,
    pathD,
    labelXY,
    showDefaultLabel: !COMPACT_NO_DEFAULT_LABEL.has(name),
    boundsLonLat,
    centroidLonLat,
    feature: feat,
    overlappingCellKeys: new Set<string>(),
    coveringTotalCells: 0,
    coveringLandCells: 0,
  };
});

export function findStateAtLonLat(lon: number, lat: number): IndiaStateFeature | null {
  for (const st of INDIA_STATES) {
    const [[minLon, minLat], [maxLon, maxLat]] = st.boundsLonLat;
    if (lon < minLon || lon > maxLon || lat < minLat || lat > maxLat) continue;
    if (geoContains(st.feature, [lon, lat])) return st;
  }
  return null;
}

function cellIntersectsState(
  lonMin: number,
  lonMax: number,
  latMin: number,
  latMax: number,
  st: IndiaStateFeature,
): boolean {
  const [[bMinLon, bMinLat], [bMaxLon, bMaxLat]] = st.boundsLonLat;
  if (lonMax < bMinLon || lonMin > bMaxLon || latMax < bMinLat || latMin > bMaxLat) {
    return false;
  }
  const lonMid = (lonMin + lonMax) * 0.5;
  const latMid = (latMin + latMax) * 0.5;
  const samples: [number, number][] = [
    [lonMid, latMid],
    [lonMin + 0.15, latMin + 0.15],
    [lonMax - 0.15, latMin + 0.15],
    [lonMin + 0.15, latMax - 0.15],
    [lonMax - 0.15, latMax - 0.15],
  ];
  for (const pt of samples) {
    if (geoContains(st.feature, pt)) return true;
  }
  // Check if compact state/UT centroid itself falls inside this 1°×1° cell (e.g. Delhi, Goa, Chandigarh, Sikkim)
  const [cLon, cLat] = st.centroidLonLat;
  if (cLon >= lonMin && cLon <= lonMax && cLat >= latMin && cLat <= latMax) {
    return true;
  }
  return false;
}

export const PROJECTED_GRID_CELLS: ProjectedGridCell[] = (() => {
  const cells: ProjectedGridCell[] = [];
  for (let i = GRID_BOUNDS.rows - 1; i >= 0; i--) {
    const lat = DATASET_LAT[i];
    const latMin = lat - 0.5;
    const latMax = lat + 0.5;
    for (let j = 0; j < GRID_BOUNDS.cols; j++) {
      const lon = DATASET_LON[j];
      const lonMin = lon - 0.5;
      const lonMax = lon + 0.5;
      const key = `${i}-${j}`;
      const lsm = LAND_SEA_MASK[i]?.[j] ?? 0;
      const orogM = OROGRAPHY_M[i]?.[j] ?? 0;

      const centerMatch = findStateAtLonLat(lon, lat);
      let inIndia = Boolean(centerMatch);

      for (const st of INDIA_STATES) {
        if (cellIntersectsState(lonMin, lonMax, latMin, latMax, st)) {
          st.overlappingCellKeys.add(key);
          st.coveringTotalCells += 1;
          if (lsm >= 0.2) st.coveringLandCells += 1;
          inIndia = true;
        }
      }

      const pathD = buildCurvilinearCellPath(INDIA_PROJECTION, lonMin, lonMax, latMin, latMax) ?? '';
      const centerXY = INDIA_PROJECTION([lon, lat]) ?? [0, 0];

      const inLakBox =
        lonMax >= LAKSHADWEEP_INSET_BOX.bounds.lonMin &&
        lonMin <= LAKSHADWEEP_INSET_BOX.bounds.lonMax &&
        latMax >= LAKSHADWEEP_INSET_BOX.bounds.latMin &&
        latMin <= LAKSHADWEEP_INSET_BOX.bounds.latMax;
      const inAndamanBox =
        lonMax >= ANDAMAN_INSET_BOX.bounds.lonMin &&
        lonMin <= ANDAMAN_INSET_BOX.bounds.lonMax &&
        latMax >= ANDAMAN_INSET_BOX.bounds.latMin &&
        latMin <= ANDAMAN_INSET_BOX.bounds.latMax;

      cells.push({
        i,
        j,
        key,
        lat,
        lon,
        lsm,
        orogM,
        inIndiaTerritory: inIndia,
        primaryStateName: centerMatch?.name ?? null,
        pathD,
        centerXY: [centerXY[0], centerXY[1]],
        lankaInsetPathD: null,
        lakshadweepInsetPathD: inLakBox
          ? buildCurvilinearCellPath(LAKSHADWEEP_PROJECTION, lonMin, lonMax, latMin, latMax)
          : null,
        andamanInsetPathD: inAndamanBox
          ? buildCurvilinearCellPath(ANDAMAN_PROJECTION, lonMin, lonMax, latMin, latMax)
          : null,
      });
    }
  }
  return cells;
})();
