import '@testing-library/jest-dom/vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { ConversationalWeatherExplorer } from '../components/ConversationalWeatherExplorer';
import { ForecastMap } from '../components/ForecastMap';
import { GridCellInspector } from '../components/GridCellInspector';
import { DATASET_LAT, DATASET_LON, LAND_SEA_MASK } from '../data/gridMetadata';
import {
  buildLocationWeatherSnapshots,
  clearMappingCache,
  compareLocationSnapshots,
  mapCoordinatesToGridCell,
  mapParsedLocations,
} from '../utils/locationGridMapper';
import { parseLocationQuery } from '../utils/locationParser';

class MockResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
}
(globalThis as unknown as { ResizeObserver: typeof ResizeObserver }).ResizeObserver =
  MockResizeObserver as unknown as typeof ResizeObserver;

function makeMockRollout(fillDayDelta = 0): number[][][][] {
  // Shape [2, 6, 32, 36]
  return Array.from({ length: 2 }, (_, d) =>
    Array.from({ length: 6 }, (_, c) =>
      Array.from({ length: 32 }, (_, i) =>
        Array.from({ length: 36 }, (_, j) => {
          const dShift = d * 1.5 + fillDayDelta;
          if (c === 0) return 298.15 + i * 0.2 + dShift; // t2m K -> ~25C+
          if (c === 1) return Math.max(0, 2.0 + (j - 12) * 0.8 + dShift); // tp mm/d (varies Vizag j=18 vs Bengaluru j=12)
          if (c === 2) return 3.0 + d * 0.5 + (i % 3); // u10 m/s
          if (c === 3) return 2.0 + (j % 2); // v10 m/s
          if (c === 4) return 100900 + i * 10; // msl Pa
          return 42.0 + (j - 10) * 0.5; // tcwv kg/m2
        }),
      ),
    ),
  );
}

describe('Offline Location Recognition Engine (locationParser)', () => {
  it('distinguishes background context (Vizag) from explicit user location (Bengaluru) in Example A', () => {
    const parsed = parseLocationQuery(
      'It was raining in Vizag yesterday. I am currently in Bengaluru. What is the weather at my location?',
    );
    expect(parsed.status).toBe('ok');
    expect(parsed.action).toBe('compare');
    expect(parsed.mentionsHistoricalContext).toBe(true);
    expect(parsed.userLocationKey).toBe('bengaluru');
    const vizag = parsed.locations.find((l) => l.key === 'visakhapatnam');
    const blr = parsed.locations.find((l) => l.key === 'bengaluru');
    expect(vizag?.role).toBe('reference');
    expect(blr?.role).toBe('user');
  });

  it('handles single inspection (Example B), explicit user live forecast (Example C), and 3-city compare (Example D)', () => {
    const b = parseLocationQuery('What is the weather in Hyderabad?');
    expect(b.status).toBe('ok');
    expect(b.action).toBe('inspect');
    expect(b.locations[0].label).toBe('Hyderabad');

    const c = parseLocationQuery('I live in Warangal. Show me the forecast.');
    expect(c.status).toBe('ok');
    expect(c.action).toBe('inspect_user');
    expect(c.userLocationKey).toBe('warangal');

    const d = parseLocationQuery('Compare rainfall in Vizag, Hyderabad and Bengaluru.');
    expect(d.status).toBe('ok');
    expect(d.action).toBe('compare');
    expect(d.focusMetric).toBe('tp');
    expect(d.locations.map((l) => l.label)).toEqual([
      'Visakhapatnam',
      'Hyderabad',
      'Bengaluru',
    ]);
  });

  it('handles ambiguous, unknown, and missing-user-location queries safely (Examples E, F, G)', () => {
    const e = parseLocationQuery('What is the weather near my college?');
    expect(e.status).toBe('ambiguous_reference');
    expect(e.clarificationMessage).toMatch(/city|district|coordinates/i);

    const f = parseLocationQuery('Show me the weather in an unknown village.');
    expect(f.status).toBe('unknown_location');
    expect(f.clarificationMessage).toMatch(/could not map/i);

    const g = parseLocationQuery('It was raining in Vizag. What is the weather at my location?');
    expect(g.status).toBe('needs_user_location');
    expect(g.locations[0]?.label).toBe('Visakhapatnam');
    expect(g.clarificationMessage).toContain('Which city or location should I use for your location?');
  });

  it('handles misspellings, Telugu script, coordinates, multiple user locations, and live weather disclosure', () => {
    const typo = parseLocationQuery('Compare Banglore and Hyderbad!');
    expect(typo.status).toBe('ok');
    expect(typo.locations.map((l) => l.label)).toEqual(['Bengaluru', 'Hyderabad']);
    expect(typo.locations[0].correctedFrom).toBe('Banglore');

    const telugu = parseLocationQuery('నేను బెంగళూరులో ఉన్నాను. విశాఖపట్నం వాన పోల్చండి.');
    expect(telugu.status).toBe('ok');
    expect(telugu.userLocationKey).toBe('bengaluru');
    expect(telugu.locations.map((l) => l.label)).toContain('Visakhapatnam');

    const coords = parseLocationQuery('Inspect 17.68, 83.22');
    expect(coords.status).toBe('ok');
    expect(coords.locations[0].isCoordinateQuery).toBe(true);
    expect(coords.locations[0].lat).toBeCloseTo(17.68, 2);

    const multiUser = parseLocationQuery('I am in Vizag and I live in Bengaluru');
    expect(multiUser.status).toBe('ambiguous_user_location');

    const live = parseLocationQuery('What is the actual live weather right now in Chennai?');
    expect(live.asksLiveWeather).toBe(true);
    expect(live.locations[0].label).toBe('Chennai');
  });
});

describe('Geospatial Coordinate-to-Grid Mapper (locationGridMapper)', () => {
  it('uses exact 32x36 dataset metadata and handles coastal, inland, offshore, shared, and out-of-domain coords', () => {
    clearMappingCache();
    expect(DATASET_LAT.length).toBe(32);
    expect(DATASET_LON.length).toBe(36);
    expect(LAND_SEA_MASK.length).toBe(32);
    expect(LAND_SEA_MASK[0].length).toBe(36);

    const blr = mapCoordinatesToGridCell(12.9716, 77.5946, 'Bengaluru', 'Karnataka');
    expect(blr.inSupportedRegion).toBe(true);
    expect(blr.latIdx).toBe(6);
    expect(blr.lonIdx).toBe(12);
    expect(blr.cellLat).toBe(12.5);
    expect(blr.cellLon).toBe(77.5);
    expect(blr.cellKind).toBe('land');
    expect(blr.confidence).toBe('High');

    const vizag = mapCoordinatesToGridCell(17.6868, 83.2185, 'Visakhapatnam', 'Andhra Pradesh');
    expect(vizag.inSupportedRegion).toBe(true);
    expect(vizag.cellKind).toBe('coastal');
    expect(vizag.confidence).toBe('Coastal Grid');

    // Nearshore Bay of Bengal water point just off Vizag adjusts onto valid land/coastal cell
    const nearOffshore = mapCoordinatesToGridCell(17.5, 84.5, 'Offshore Test', 'Bay of Bengal');
    expect(nearOffshore.inSupportedRegion).toBe(true);
    expect(nearOffshore.usedNearestLandFallback).toBe(true);
    expect(nearOffshore.landSeaMask).toBeGreaterThanOrEqual(0.2);

    // Outside supported model domain (London)
    const outside = mapCoordinatesToGridCell(51.5072, -0.1276, 'London', 'UK');
    expect(outside.inSupportedRegion).toBe(false);
    expect(outside.confidence).toBe('Outside Model Domain');
    expect(outside.nearestSupportedCity).toBeTruthy();

    // Shared-cell detection (Vijayawada & Amaravati share 16.5N, 80.5E)
    const parsedShared = parseLocationQuery('Compare Vijayawada and Amaravati');
    const mappedShared = mapParsedLocations(parsedShared.locations);
    expect(mappedShared[0].latIdx).toBe(mappedShared[1].latIdx);
    expect(mappedShared[0].lonIdx).toBe(mappedShared[1].lonIdx);
    expect(mappedShared[0].sharedCellWith).toContain('Amaravati');
  });

  it('extracts all 6 atmospheric channels and compares multiple locations accurately from one rollout', () => {
    const rollout = makeMockRollout(0);
    const parsed = parseLocationQuery('Compare rainfall in Vizag and Bengaluru');
    const mapped = mapParsedLocations(parsed.locations);
    const snaps = buildLocationWeatherSnapshots(mapped, rollout[0]);
    const comp = compareLocationSnapshots(snaps);

    expect(snaps[0].weather?.temperatureC).toBeCloseTo(25 + 11 * 0.2, 2);
    expect(snaps[0].weather?.pressureHpa).toBeCloseTo(1010.1, 1);
    expect(comp).not.toBeNull();
    expect(comp?.rainiest?.name).toBe('Visakhapatnam'); // higher j=18 vs Bengaluru j=12
    expect(comp?.highlights[0]).toContain('Visakhapatnam');
  });
});

describe('ConversationalWeatherExplorer UI & Sync Behavior', () => {
  it('renders comparison cards, synchronizes across day & mode changes, and handles clear/loading states', () => {
    const rolloutPrime = makeMockRollout(0);
    const rolloutMulti = makeMockRollout(3);
    const onSelectCell = vi.fn();
    const onSubmit = vi.fn();
    const onClear = vi.fn();
    const q = 'It was raining in Vizag yesterday. I am currently in Bengaluru. What is the weather at my location?';
    const parsed = parseLocationQuery(q);

    const { rerender } = render(
      <ConversationalWeatherExplorer
        query={q}
        onChangeQuery={() => {}}
        parsedQuery={parsed}
        onSubmitQuery={onSubmit}
        onClearQuery={onClear}
        dayIdx={0}
        activeState3d={rolloutPrime[0]}
        baselineState3d={null}
        modeLabel="Prime Baseline"
        isMultiverse={false}
        modelName="MonsoonVerse-LocalResNet-v4"
        lastSimAt="07:25:00"
        loading={false}
        simError={null}
        selectedCell={null}
        onSelectCell={onSelectCell}
      />,
    );

    expect(screen.getByTestId('location-card-visakhapatnam')).toBeInTheDocument();
    expect(screen.getByTestId('location-card-bengaluru')).toBeInTheDocument();
    expect(screen.getByText(/Your Location/)).toBeInTheDocument();
    expect(screen.getByText(/Reference Context/)).toBeInTheDocument();
    expect(screen.getByText(/MonsoonVerse Simulated Forecast Metadata/i)).toBeInTheDocument();

    // Inspect cell button triggers onSelectCell with Bengaluru coordinates
    const inspectBtns = screen.getAllByRole('button', { name: /Inspect Cell/i });
    fireEvent.click(inspectBtns[1]);
    expect(onSelectCell).toHaveBeenCalledWith(expect.objectContaining({ latIdx: 6, lonIdx: 12 }));

    // Re-render at Day 2 + Multiverse mode and verify deltas appear
    rerender(
      <ConversationalWeatherExplorer
        query={q}
        onChangeQuery={() => {}}
        parsedQuery={parsed}
        onSubmitQuery={onSubmit}
        onClearQuery={onClear}
        dayIdx={1}
        activeState3d={rolloutMulti[1]}
        baselineState3d={rolloutPrime[1]}
        modeLabel="Multiverse (Warm Bay of Bengal)"
        isMultiverse={true}
        modelName="MonsoonVerse-LocalResNet-v4"
        lastSimAt="07:25:00"
        loading={false}
        simError={null}
        selectedCell={null}
        onSelectCell={onSelectCell}
      />,
    );
    expect(screen.getAllByText(/Forecast Day 2/).length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText(/Δ \+3\.00 mm\/d/).length).toBeGreaterThanOrEqual(1);

    fireEvent.click(screen.getByRole('button', { name: /Clear location query/i }));
    expect(onClear).toHaveBeenCalled();
  });

  it('integrates ForecastMap markers, GridCellInspector city provenance, and honest loading/error states', () => {
    const rolloutPrime = makeMockRollout(0);
    const onSelectCell = vi.fn();
    const grid = Array.from({ length: 32 }, (_, i) =>
      Array.from({ length: 36 }, (__, j) => rolloutPrime[0][1][i][j]),
    );
    const marker = {
      key: 'bengaluru',
      label: 'Bengaluru',
      state: 'Karnataka',
      role: 'user' as const,
      latIdx: 6,
      lonIdx: 12,
      cellLat: 12.5,
      cellLon: 77.5,
      distanceKm: 52,
      landSeaMask: 0.989,
      confidence: 'High',
    };

    render(
      <>
        <ForecastMap
          title="Test Prime Map"
          grid={grid}
          unit="mm/day"
          palette="precip"
          locationMarkers={[marker]}
          selectedCell={{ latIdx: 6, lonIdx: 12, lat: 12.5, lon: 77.5 }}
          onSelectCell={onSelectCell}
        />
        <GridCellInspector
          selectedCell={{ latIdx: 6, lonIdx: 12, lat: 12.5, lon: 77.5 }}
          selectedRegion="Western Ghats & Konkan"
          dayIdx={0}
          activeState3d={rolloutPrime[0]}
          scenarioLabel="Prime"
          locationMarkers={[marker]}
          onClearCell={() => {}}
        />
        <ConversationalWeatherExplorer
          query="Show rainfall in Vizag."
          onChangeQuery={() => {}}
          parsedQuery={parseLocationQuery('Show rainfall in Vizag.')}
          onSubmitQuery={() => {}}
          onClearQuery={() => {}}
          dayIdx={0}
          activeState3d={null}
          modeLabel="Prime Baseline"
          isMultiverse={false}
          modelName="MonsoonVerse-LocalResNet-v4"
          lastSimAt={null}
          loading={false}
          simError="Simulated network timeout"
          selectedCell={null}
          onSelectCell={onSelectCell}
        />
      </>,
    );

    const mapPin = screen.getByTestId('map-marker-bengaluru');
    expect(mapPin).toHaveTextContent('Bengaluru (You)');
    fireEvent.click(mapPin);
    expect(onSelectCell).toHaveBeenCalledWith({ latIdx: 6, lonIdx: 12, lat: 12.5, lon: 77.5 });
    expect(screen.getByText(/Bengaluru \(Karnataka\) · Your Location/)).toBeInTheDocument();
    expect(screen.getByText(/without fabricated weather numbers/i)).toBeInTheDocument();
  });
});
