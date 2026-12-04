import { geoArea } from 'd3-geo';
import { describe, expect, it } from 'vitest';
import { DATASET_LAT, DATASET_LON, LAND_SEA_MASK, OROGRAPHY_M } from '../data/gridMetadata';
import { INDIAN_LOCATIONS } from '../data/indianLocations';
import {
  ANDAMAN_INSET_BOX,
  ANDAMAN_INSET_STATE_D,
  findStateAtLonLat,
  GRATICULE_PATH_D,
  INDIA_GEO_ATTRIBUTION,
  INDIA_OUTER_BORDER_D,
  INDIA_STATE_BORDERS_D,
  INDIA_STATES,
  INDIA_UT_BORDERS_D,
  LAKSHADWEEP_INSET_BOX,
  LAKSHADWEEP_INSET_STATE_D,
  MODEL_DOMAIN_BORDER_D,
  PROJECTED_GRID_CELLS,
  projectAndamanPoint,
  projectLakshadweepPoint,
  projectPoint,
  SRI_LANKA_PATH_D,
  SVG_VIEWBOX,
} from '../utils/indiaGeo';
import { mapCoordinatesToGridCell } from '../utils/locationGridMapper';

const EXPECTED_NORTHEAST_STATES = [
  'Arunachal Pradesh',
  'Assam',
  'Manipur',
  'Meghalaya',
  'Mizoram',
  'Nagaland',
  'Sikkim',
  'Tripura',
];

const EXPECTED_UNION_TERRITORIES = [
  'Andaman and Nicobar Islands',
  'Chandigarh',
  'Dadra and Nagar Haveli and Daman and Diu',
  'Delhi',
  'Jammu and Kashmir',
  'Ladakh',
  'Lakshadweep',
  'Puducherry',
];

const VALIDATION_CITIES: { name: string; expectedAdmin: string; lat: number; lon: number }[] = [
  { name: 'New Delhi', expectedAdmin: 'Delhi', lat: 28.6139, lon: 77.209 },
  { name: 'Mumbai', expectedAdmin: 'Maharashtra', lat: 19.076, lon: 72.8777 },
  { name: 'Bengaluru', expectedAdmin: 'Karnataka', lat: 12.9716, lon: 77.5946 },
  { name: 'Chennai', expectedAdmin: 'Tamil Nadu', lat: 13.0827, lon: 80.2707 },
  { name: 'Hyderabad', expectedAdmin: 'Telangana', lat: 17.385, lon: 78.4867 },
  { name: 'Kolkata', expectedAdmin: 'West Bengal', lat: 22.5726, lon: 88.3639 },
  { name: 'Visakhapatnam', expectedAdmin: 'Andhra Pradesh', lat: 17.6868, lon: 83.2185 },
  { name: 'Thiruvananthapuram', expectedAdmin: 'Kerala', lat: 8.5241, lon: 76.9366 },
  { name: 'Jaipur', expectedAdmin: 'Rajasthan', lat: 26.9124, lon: 75.7873 },
  { name: 'Lucknow', expectedAdmin: 'Uttar Pradesh', lat: 26.8467, lon: 80.9462 },
  { name: 'Guwahati', expectedAdmin: 'Assam', lat: 26.1445, lon: 91.7362 },
  { name: 'Srinagar', expectedAdmin: 'Jammu and Kashmir', lat: 34.0837, lon: 74.7973 },
  { name: 'Port Blair', expectedAdmin: 'Andaman and Nicobar Islands', lat: 11.6234, lon: 92.7265 },
  { name: 'Kavaratti', expectedAdmin: 'Lakshadweep', lat: 10.5667, lon: 72.6417 },
];

describe('India Cartographic Reconstruction & Climate Grid Alignment', () => {
  it('contains all 28 States and 8 Union Territories with valid non-inverted polygons', () => {
    expect(INDIA_STATES).toHaveLength(36);
    const states = INDIA_STATES.filter((s) => !s.isUT);
    const uts = INDIA_STATES.filter((s) => s.isUT);
    expect(states).toHaveLength(28);
    expect(uts).toHaveLength(8);
    expect(INDIA_GEO_ATTRIBUTION.statesCount).toBe(28);
    expect(INDIA_GEO_ATTRIBUTION.unionTerritoriesCount).toBe(8);
    expect(INDIA_GEO_ATTRIBUTION.sourceUrl).toContain('github.com/datameet/maps');
    expect(INDIA_GEO_ATTRIBUTION.license).toContain('CC BY 4.0');
    expect(INDIA_GEO_ATTRIBUTION.license).toContain('DataMeet');

    const uniqueNames = new Set(INDIA_STATES.map((s) => s.name));
    expect(uniqueNames.size).toBe(36);

    for (const ne of EXPECTED_NORTHEAST_STATES) {
      expect(uniqueNames.has(ne)).toBe(true);
    }
    for (const ut of EXPECTED_UNION_TERRITORIES) {
      expect(uniqueNames.has(ut)).toBe(true);
    }

    // Verify spherical polygon areas are positive and non-inverted (< 0.15 steradians)
    for (const st of INDIA_STATES) {
      expect(st.pathD.length).toBeGreaterThan(20);
      const area = geoArea(st.feature);
      expect(area).toBeGreaterThan(0);
      expect(area).toBeLessThan(0.15);
    }
  });

  it('includes shared border meshes, Sri Lanka context, graticules, and island insets', () => {
    expect(INDIA_OUTER_BORDER_D.length).toBeGreaterThan(100);
    expect(INDIA_STATE_BORDERS_D.length).toBeGreaterThan(100);
    expect(INDIA_UT_BORDERS_D.length).toBeGreaterThan(50);
    expect(SRI_LANKA_PATH_D.length).toBeGreaterThan(30);
    expect(GRATICULE_PATH_D.length).toBeGreaterThan(50);
    expect(MODEL_DOMAIN_BORDER_D.length).toBeGreaterThan(40);
    expect(LAKSHADWEEP_INSET_STATE_D.length).toBeGreaterThan(40);
    expect(ANDAMAN_INSET_STATE_D.length).toBeGreaterThan(40);
  });

  it('uses Lambert Conformal Conic projection cleanly without clipping or axis stretching', () => {
    // South-North span (Kerala -> Ladakh) vs West-East span (Kutch -> Arunachal)
    const south = projectPoint(77.5, 8.1)!;
    const north = projectPoint(77.5, 37.0)!;
    const west = projectPoint(68.2, 23.8)!;
    const east = projectPoint(97.3, 28.0)!;

    expect(south).not.toBeNull();
    expect(north).not.toBeNull();
    expect(west).not.toBeNull();
    expect(east).not.toBeNull();

    // SVG Y increases downward: north must be smaller Y than south
    expect(north[1]).toBeLessThan(south[1]);
    // SVG X increases eastward: west must be smaller X than east
    expect(west[0]).toBeLessThan(east[0]);

    // Conic convergence: longitudinal span at 35°N must be narrower than at 10°N
    const wLow = projectPoint(70, 10)![0];
    const eLow = projectPoint(90, 10)![0];
    const wHigh = projectPoint(70, 35)![0];
    const eHigh = projectPoint(90, 35)![0];
    expect(eHigh - wHigh).toBeLessThan(eLow - wLow);

    // Every corner of mainland India & 32x36 grid stays inside viewBox bounds
    for (const [lon, lat] of [
      [65.0, 6.0],
      [101.0, 6.0],
      [65.0, 38.0],
      [101.0, 38.0],
      [68.1, 23.6],
      [97.38, 28.0],
      [77.5, 37.07],
    ]) {
      const pt = projectPoint(lon, lat)!;
      expect(pt[0]).toBeGreaterThanOrEqual(0);
      expect(pt[0]).toBeLessThanOrEqual(SVG_VIEWBOX.width);
      expect(pt[1]).toBeGreaterThanOrEqual(0);
      expect(pt[1]).toBeLessThanOrEqual(SVG_VIEWBOX.height);
    }
  });

  it('aligns all 1,152 (32x36) NetCDF climate cells and distinguishes land/India vs maritime cells', () => {
    expect(DATASET_LAT).toHaveLength(32);
    expect(DATASET_LON).toHaveLength(36);
    expect(DATASET_LAT[0]).toBe(6.5);
    expect(DATASET_LAT[31]).toBe(37.5);
    expect(DATASET_LON[0]).toBe(65.5);
    expect(DATASET_LON[35]).toBe(100.5);
    expect(PROJECTED_GRID_CELLS).toHaveLength(32 * 36);

    for (const cell of PROJECTED_GRID_CELLS) {
      expect(cell.pathD.startsWith('M')).toBe(true);
      expect(cell.pathD.endsWith('Z')).toBe(true);
    }

    // Central India inland cell (23.5N, 78.5E) -> MP, high land-sea mask
    const centralCell = PROJECTED_GRID_CELLS.find((c) => c.lat === 23.5 && c.lon === 78.5)!;
    expect(centralCell.inIndiaTerritory).toBe(true);
    expect(centralCell.primaryStateName).toBe('Madhya Pradesh');
    expect(centralCell.lsm).toBeGreaterThan(0.95);

    // Ladakh Himalayan cell (34.5N, 77.5E) -> Ladakh UT, > 3000m orography
    const ladakhCell = PROJECTED_GRID_CELLS.find((c) => c.lat === 34.5 && c.lon === 77.5)!;
    expect(ladakhCell.inIndiaTerritory).toBe(true);
    expect(ladakhCell.primaryStateName).toBe('Ladakh');
    expect(OROGRAPHY_M[ladakhCell.i][ladakhCell.j]).toBeGreaterThan(3000);

    // Open Arabian Sea cell (12.5N, 66.5E) -> Outside Indian territory, LSM = 0
    const seaCell = PROJECTED_GRID_CELLS.find((c) => c.lat === 12.5 && c.lon === 66.5)!;
    expect(seaCell.inIndiaTerritory).toBe(false);
    expect(seaCell.primaryStateName).toBeNull();
    expect(LAND_SEA_MASK[seaCell.i][seaCell.j]).toBe(0);
  });

  it('validates geographic coordinates, state containment, and grid mapping for all 14 Indian cities + islands', () => {
    for (const city of VALIDATION_CITIES) {
      const rec = INDIAN_LOCATIONS.find(
        (r) => r.canonicalName.toLowerCase() === city.name.toLowerCase(),
      );
      expect(rec, `Offline DB missing ${city.name}`).toBeDefined();
      expect(Math.abs(rec!.lat - city.lat)).toBeLessThan(0.15);
      expect(Math.abs(rec!.lon - city.lon)).toBeLessThan(0.15);

      const stateHit = findStateAtLonLat(rec!.lon, rec!.lat);
      expect(stateHit?.name, `Poly mismatch for ${city.name}`).toBe(city.expectedAdmin);

      const mainPt = projectPoint(rec!.lon, rec!.lat);
      expect(mainPt).not.toBeNull();
      expect(mainPt![0]).toBeGreaterThan(0);
      expect(mainPt![0]).toBeLessThan(SVG_VIEWBOX.width);
      expect(mainPt![1]).toBeGreaterThan(0);
      expect(mainPt![1]).toBeLessThan(SVG_VIEWBOX.height);

      const mapped = mapCoordinatesToGridCell(rec!.lat, rec!.lon, rec!.canonicalName, rec!.state);
      expect(mapped.inSupportedRegion).toBe(true);
      expect(mapped.latIdx).toBeGreaterThanOrEqual(0);
      expect(mapped.lonIdx).toBeGreaterThanOrEqual(0);
    }

    // Island inset coordinate projections
    const kavarattiPt = projectLakshadweepPoint(72.6417, 10.5667)!;
    expect(kavarattiPt[0]).toBeGreaterThan(0);
    expect(kavarattiPt[0]).toBeLessThan(LAKSHADWEEP_INSET_BOX.width);
    expect(kavarattiPt[1]).toBeGreaterThan(0);
    expect(kavarattiPt[1]).toBeLessThan(LAKSHADWEEP_INSET_BOX.height);

    const portBlairPt = projectAndamanPoint(92.7265, 11.6234)!;
    expect(portBlairPt[0]).toBeGreaterThan(0);
    expect(portBlairPt[0]).toBeLessThan(ANDAMAN_INSET_BOX.width);
    expect(portBlairPt[1]).toBeGreaterThan(0);
    expect(portBlairPt[1]).toBeLessThan(ANDAMAN_INSET_BOX.height);

    // Out-of-domain honesty check
    const london = mapCoordinatesToGridCell(51.5074, -0.1278, 'London', 'UK');
    expect(london.inSupportedRegion).toBe(false);
    expect(london.cellKind).toBe('outside');
    expect(london.confidence).toBe('Outside Model Domain');
  });
});
