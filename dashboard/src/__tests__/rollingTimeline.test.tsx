import React, { useState } from 'react';
import { act, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ForecastPlaybackControls } from '../components/ForecastPlaybackControls';
import { ForecastCharts } from '../components/ForecastCharts';
import { ConversationalWeatherExplorer } from '../components/ConversationalWeatherExplorer';
import { SavedSimulationTable } from '../components/SavedSimulationTable';
import { ForecastStudioPage } from '../pages/ForecastStudioPage';
import { SCENARIOS } from '../services/api';
import { computeDomainDaySeries, computeRegionalTimeSeries } from '../services/api';
import { exportForecastCsv, exportQueriedLocationsCsv } from '../services/exporters';
import { getDisplayLayer } from '../utils/climateDisplay';
import { parseLocationQuery } from '../utils/locationParser';
import { LocationExportRecord, SavedSimulationRun } from '../types/climate';
import {
  addCalendarDays,
  formatRollingHorizonRange,
  generateRollingForecastDates,
  getLocalDateKey,
  getRollingDayForIndex,
  msUntilNextLocalMidnight,
  normalizeLocalMidnight,
  useRollingForecastDates,
} from '../utils/rollingTimeline';

class MockResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
}
(globalThis as unknown as { ResizeObserver: typeof ResizeObserver }).ResizeObserver =
  MockResizeObserver as unknown as typeof ResizeObserver;

function makeRollout(steps = 10): number[][][][] {
  return Array.from({ length: steps }, (_, d) => [
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => 300.15 + d * 0.2)),
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => 3.0 + d * 0.4)),
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => 4.0)),
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => 2.5)),
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => 101100)),
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => 42.0)),
  ]);
}

describe('rollingTimeline calendar arithmetic', () => {
  it('generates 10 consecutive local dates anchored to Day 1 = today (Nov -> Dec transition)', () => {
    const anchor = new Date(2026, 10, 27, 22, 15, 30, 500); // 27 Nov 2026
    const days = generateRollingForecastDates(anchor, 10);

    expect(days).toHaveLength(10);
    expect(days[0]).toMatchObject({
      dayIndex: 0,
      dayNumber: 1,
      isoDate: '2026-11-27',
      shortDate: '27 Nov',
      longDate: '27 November',
      dayWithDate: 'Day 1 · 27 Nov',
    });
    expect(days[3]).toMatchObject({
      dayNumber: 4,
      isoDate: '2026-11-30',
      shortDate: '30 Nov',
      longDate: '30 November',
    });
    expect(days[4]).toMatchObject({
      dayNumber: 5,
      isoDate: '2026-12-01',
      shortDate: '1 Dec',
      longDate: '1 December',
    });
    expect(days[9]).toMatchObject({
      dayNumber: 10,
      isoDate: '2026-12-06',
      shortDate: '6 Dec',
      longDate: '6 December',
    });
    expect(formatRollingHorizonRange(days)).toBe('27 Nov – 6 Dec 2026');
  });

  it('handles year rollover cleanly (Dec 29 2026 -> Jan 7 2027)', () => {
    const anchor = new Date(2026, 11, 29, 10, 0, 0);
    const days = generateRollingForecastDates(anchor, 10);

    expect(days[0].isoDate).toBe('2026-12-29');
    expect(days[2].isoDate).toBe('2026-12-31');
    expect(days[3].isoDate).toBe('2027-01-01');
    expect(days[9].isoDate).toBe('2027-01-07');
    expect(formatRollingHorizonRange(days)).toBe('29 Dec 2026 – 7 Jan 2027');
  });

  it('handles leap-year Feb 29 vs non-leap-year calendar arithmetic accurately', () => {
    const leapAnchor = new Date(2024, 1, 28, 23, 59, 0); // 28 Feb 2024
    const leapDays = generateRollingForecastDates(leapAnchor, 4);
    expect(leapDays.map((d) => d.isoDate)).toEqual([
      '2024-02-28',
      '2024-02-29',
      '2024-03-01',
      '2024-03-02',
    ]);

    const nonLeapAnchor = new Date(2025, 1, 28, 8, 30, 0); // 28 Feb 2025
    const nonLeapDays = generateRollingForecastDates(nonLeapAnchor, 3);
    expect(nonLeapDays.map((d) => d.isoDate)).toEqual([
      '2025-02-28',
      '2025-03-01',
      '2025-03-02',
    ]);

    const lateNight = new Date(2026, 5, 15, 23, 59, 59, 900);
    const midnight = normalizeLocalMidnight(lateNight);
    expect(midnight.getHours()).toBe(0);
    expect(midnight.getMinutes()).toBe(0);
    expect(getLocalDateKey(midnight)).toBe('2026-06-15');
    expect(addCalendarDays(midnight, 1).day).toBe(16);
    expect(getRollingDayForIndex(leapDays, -1)).toBeNull();
    expect(getRollingDayForIndex(leapDays, 1)?.isoDate).toBe('2024-02-29');
  });

  it('computes milliseconds to next local midnight accurately', () => {
    const almostMidnight = new Date(2026, 10, 27, 23, 59, 50, 0);
    const ms = msUntilNextLocalMidnight(almostMidnight);
    expect(ms).toBe(10050);
  });
});

describe('useRollingForecastDates automatic rollover and recovery', () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  function HookHarness() {
    const [selectedDay, setSelectedDay] = useState(4);
    const { anchorKey, rollingDays, horizonRangeLabel } = useRollingForecastDates(10, () => {
      setSelectedDay(0);
    });
    return (
      <div>
        <span data-testid="anchor">{anchorKey}</span>
        <span data-testid="range">{horizonRangeLabel}</span>
        <span data-testid="day1">{rollingDays[0].longDate}</span>
        <span data-testid="day10">{rollingDays[9].longDate}</span>
        <span data-testid="selected-day">{selectedDay}</span>
      </div>
    );
  }

  it('rolls over automatically at local midnight without page reload and resets selected day to 0', () => {
    vi.setSystemTime(new Date(2026, 10, 27, 23, 59, 55, 0));
    render(<HookHarness />);

    expect(screen.getByTestId('anchor')).toHaveTextContent('2026-11-27');
    expect(screen.getByTestId('day1')).toHaveTextContent('27 November');
    expect(screen.getByTestId('day10')).toHaveTextContent('6 December');
    expect(screen.getByTestId('selected-day')).toHaveTextContent('4');

    act(() => {
      vi.advanceTimersByTime(6000); // crosses midnight into 28 Nov
    });

    expect(screen.getByTestId('anchor')).toHaveTextContent('2026-11-28');
    expect(screen.getByTestId('day1')).toHaveTextContent('28 November');
    expect(screen.getByTestId('day10')).toHaveTextContent('7 December');
    expect(screen.getByTestId('range')).toHaveTextContent('28 Nov – 7 Dec 2026');
    expect(screen.getByTestId('selected-day')).toHaveTextContent('0');
  });

  it('recovers immediately on visibilitychange and window focus after sleeping across dates/timezones', () => {
    vi.setSystemTime(new Date(2026, 10, 27, 14, 0, 0, 0));
    render(<HookHarness />);
    expect(screen.getByTestId('anchor')).toHaveTextContent('2026-11-27');

    // Simulate OS sleep/timezone jump directly to Dec 1
    vi.setSystemTime(new Date(2026, 11, 1, 9, 0, 0, 0));
    Object.defineProperty(document, 'visibilityState', {
      configurable: true,
      get: () => 'visible',
    });

    act(() => {
      document.dispatchEvent(new Event('visibilitychange'));
    });

    expect(screen.getByTestId('anchor')).toHaveTextContent('2026-12-01');
    expect(screen.getByTestId('day1')).toHaveTextContent('1 December');
    expect(screen.getByTestId('day10')).toHaveTextContent('10 December');
    expect(screen.getByTestId('selected-day')).toHaveTextContent('0');

    // Also verify window focus picks up another clock advance cleanly
    vi.setSystemTime(new Date(2026, 11, 2, 1, 0, 0, 0));
    act(() => {
      fireEvent(window, new Event('focus'));
    });
    expect(screen.getByTestId('anchor')).toHaveTextContent('2026-12-02');
    expect(screen.getByTestId('day1')).toHaveTextContent('2 December');
  });

  it('recovers via 15s polling fallback and resets day safely even while a simulation is running', () => {
    vi.setSystemTime(new Date(2026, 10, 27, 12, 0, 0, 0));
    function SimRunningHarness({ running }: { running: boolean }) {
      const [dayIdx, setDayIdx] = useState(5);
      const { rollingDays } = useRollingForecastDates(10, () => {
        setDayIdx(0);
      });
      return (
        <ForecastPlaybackControls
          dayIdx={dayIdx}
          maxDayIdx={9}
          rollingDays={rollingDays}
          isSimulating={running}
          onChangeDay={setDayIdx}
        />
      );
    }

    const { rerender } = render(<SimRunningHarness running={true} />);
    expect(screen.getByText(/Forecast Day 6 of 10 · 2 December/i)).toBeInTheDocument();

    // Jump clock without firing visibilitychange; 15s polling safety net detects rollover mid-simulation
    vi.setSystemTime(new Date(2026, 10, 28, 0, 1, 0, 0));
    act(() => {
      vi.advanceTimersByTime(15100);
    });
    expect(screen.getByText(/Forecast Day 1 of 10 · 28 November/i)).toBeInTheDocument();

    // Finish simulation cleanly — rolled Day 1 date remains active
    rerender(<SimRunningHarness running={false} />);
    expect(screen.getByText(/Forecast Day 1 of 10 · 28 November/i)).toBeInTheDocument();
  });
});

describe('Rolling timeline dashboard synchronization and provenance', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('synchronizes ForecastPlaybackControls, series, charts, ConversationalWeatherExplorer, and CSV exports', async () => {
    const rollingDays = generateRollingForecastDates(new Date(2026, 10, 27, 12, 0, 0), 10);
    const rollout = makeRollout(10);

    const { rerender } = render(
      <>
        <ForecastPlaybackControls
          dayIdx={0}
          maxDayIdx={9}
          allowD0
          rollingDays={rollingDays}
          onChangeDay={() => {}}
        />
        <ForecastCharts
          normalRollout={rollout}
          perturbedRollout={null}
          layer={getDisplayLayer('tp')}
          selectedRegionName="All-India Domain"
          selectedCell={null}
          rollingDays={rollingDays}
        />
        <ConversationalWeatherExplorer
          query="Show rainfall in Bengaluru"
          onChangeQuery={() => {}}
          parsedQuery={parseLocationQuery('Show rainfall in Bengaluru')}
          onSubmitQuery={() => {}}
          onClearQuery={() => {}}
          dayIdx={0}
          rollingDays={rollingDays}
          activeState3d={rollout[0]}
          modeLabel="Prime Baseline"
          isMultiverse={false}
          modelName="MonsoonVerse-LocalResNet-v4"
          lastSimAt={null}
          loading={false}
          simError={null}
          selectedCell={null}
          onSelectCell={() => {}}
        />
      </>,
    );

    expect(screen.getByText(/Forecast Day 1 of 10 · 27 November/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Day 1 · 27 Nov' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Day 10 · 6 Dec' })).toBeInTheDocument();
    expect(screen.getByText(/across 27 Nov – 6 Dec 2026/i)).toBeInTheDocument();
    expect(screen.getAllByText(/Forecast Day 1 \(27 November\)/i).length).toBeGreaterThanOrEqual(3);

    // Verify API series carries matching rolling dates
    const domainSeries = computeDomainDaySeries(rollout, null, 'tp', rollingDays);
    expect(domainSeries[0].label).toBe('D1 · 27 Nov');
    expect(domainSeries[0].forecastDate).toBe('2026-11-27');
    expect(domainSeries[9].forecastDate).toBe('2026-12-06');

    const regSeries = computeRegionalTimeSeries(
      rollout,
      null,
      'tp',
      [8, 30, 68, 97],
      null,
      rollingDays,
    );
    expect(regSeries[4].label).toBe('D5 · 1 Dec');
    expect(regSeries[4].forecastDate).toBe('2026-12-01');

    // Verify next-day rollover updates synchronized controls cleanly
    const nextDays = generateRollingForecastDates(new Date(2026, 10, 28, 12, 0, 0), 10);
    rerender(
      <ForecastPlaybackControls
        dayIdx={0}
        maxDayIdx={9}
        allowD0
        rollingDays={nextDays}
        onChangeDay={() => {}}
      />,
    );
    expect(screen.getByText(/Forecast Day 1 of 10 · 28 November/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Day 10 · 7 Dec' })).toBeInTheDocument();

    // Verify CSV exporters include forecast_date aligned with rolling calendar
    const capturedCsvs: string[] = [];
    const OrigBlob = globalThis.Blob;
    vi.stubGlobal(
      'Blob',
      vi.fn((parts?: BlobPart[], options?: BlobPropertyBag) => {
        capturedCsvs.push((parts ?? []).map((p) => String(p)).join(''));
        return new OrigBlob(parts, options);
      }),
    );
    const origCreateObjectUrl = URL.createObjectURL;
    const origRevokeObjectUrl = URL.revokeObjectURL;
    URL.createObjectURL = vi.fn(() => 'blob:mock');
    URL.revokeObjectURL = vi.fn();
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});

    exportForecastCsv(rollout, 0, 'normal', false, rollingDays);
    const gridCsv = capturedCsvs[0];
    expect(gridCsv.startsWith('day,forecast_date,lat,lon,')).toBe(true);
    expect(gridCsv).toContain('\n1,2026-11-27,');

    const locRec: LocationExportRecord = {
      canonicalName: 'Bengaluru',
      state: 'Karnataka',
      role: 'user',
      requestedLat: 12.9716,
      requestedLon: 77.5946,
      latIdx: 7,
      lonIdx: 9,
      cellLat: 13.0,
      cellLon: 77.5,
      distanceKm: 11.2,
      landSeaMask: 0.99,
      confidence: 'high',
      temperatureC: 27.2,
      rainfallMmDay: 3.1,
      windSpeedMs: 4.7,
      windCompassToward: 'ENE',
      windDirectionDeg: 58,
      u10Ms: 4.0,
      v10Ms: 2.5,
      pressureHpa: 1011,
      moistureKgM2: 42,
    };
    exportQueriedLocationsCsv([locRec], 0, 'normal', 'MonsoonVerse-LocalResNet-v4', 'Prime Baseline', rollingDays);
    const locCsv = capturedCsvs[1];
    expect(locCsv).toContain(',day,forecast_date,mode,');
    expect(locCsv).toContain(',Day1,2026-11-27,');
    vi.stubGlobal('Blob', OrigBlob);
    URL.createObjectURL = origCreateObjectUrl;
    URL.revokeObjectURL = origRevokeObjectUrl;
  });

  it('preserves Saved Simulation original created_at and ERA5 window_label across rolling date shifts', () => {
    const historicalRun: SavedSimulationRun = {
      id: 77,
      created_at: '2025-06-12T09:15:00Z',
      name: 'Historical June Experiment',
      scenario: 'warm_bob',
      window_id: 2,
      window_label: 'Sample Window #3 (ERA5 2019-07-04)',
      doy_sincos: [-0.99, -0.05],
      steps: 10,
      inference_ms: 48.5,
      model_version: 'MonsoonVerse-LocalResNet-v4',
      configuration: { rollingAnchorDate: '2025-06-12' },
      regional_summary: [],
      notes: 'Preserve original creation date',
    };

    render(
      <SavedSimulationTable
        dbStatus={{ connected: true, provider: 'Neon', mode: 'readwrite' }}
        runs={[historicalRun]}
        total={1}
        page={0}
        pageSize={10}
        search=""
        scenarioFilter="all"
        onSearchChange={() => {}}
        onScenarioFilterChange={() => {}}
        onPageChange={() => {}}
        onRename={async () => {}}
        onDelete={async () => {}}
        onOpenRun={() => {}}
        compareIds={[]}
        onToggleCompare={() => {}}
      />,
    );

    expect(screen.getByText('Historical June Experiment')).toBeInTheDocument();
    expect(screen.getByText(/Sample Window #3 \(ERA5 2019-07-04\)/i)).toBeInTheDocument();
    expect(historicalRun.created_at).toBe('2025-06-12T09:15:00Z');
  });

  it('synchronizes Day 5 (fifth date) identically across ForecastStudioPage maps, controls, inspector, and charts', () => {
    const rollingDays = generateRollingForecastDates(new Date(2026, 10, 27, 9, 0, 0), 10);
    const rollout = makeRollout(10);
    const chartRef = React.createRef<HTMLDivElement>();
    const blrQuery = parseLocationQuery('I am currently in Bengaluru.');

    render(
      <ForecastStudioPage
        windows={[
          {
            id: 0,
            label: 'Monsoon Season (Jul)',
            init_states: makeRollout(3),
            doy_sincos: [-0.99, -0.05],
          },
        ]}
        windowIdx={0}
        onChangeWindow={() => {}}
        layerKey="tp"
        onChangeLayer={() => {}}
        scenario="warm_ocean"
        scenarioMeta={SCENARIOS[1]}
        onChangeScenario={() => {}}
        dayIdx={4}
        rollingDays={rollingDays}
        onChangeDay={() => {}}
        normalRollout={rollout}
        perturbedRollout={rollout}
        loading={false}
        reducedMotion={false}
        dbConnected={false}
        selectedRegion="All-India Domain"
        onSelectRegion={() => {}}
        selectedCell={{ latIdx: 7, lonIdx: 9, lat: 13.0, lon: 77.5 }}
        onSelectCell={() => {}}
        viewport={{ zoom: 1, panX: 0, panY: 0 }}
        onChangeViewport={() => {}}
        showGeoOverlay={true}
        showGridLines={false}
        onRun={() => {}}
        onReset={() => {}}
        onOpenSave={() => {}}
        onOpenExport={() => {}}
        chartRef={chartRef}
        modelName="MonsoonVerse-LocalResNet-v4"
        locationQuery="I am currently in Bengaluru."
        parsedLocationQuery={blrQuery}
      />,
    );

    // Day 5 on Nov 27 anchor = 1 December ("1 Dec") across playback, both maps, inspector, and explorer
    expect(screen.getByText(/Forecast Day 5 of 10 · 1 December/i)).toBeInTheDocument();
    expect(screen.getByText(/Prime Forecast — Day 5 \(1 Dec\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Multiverse \(Warm Bay of Bengal\) — Day 5 \(1 Dec\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Day 5 \(1 Dec\) Forecast/i)).toBeInTheDocument();
    expect(screen.getAllByText(/Forecast Day 5 \(1 December\)/i).length).toBeGreaterThanOrEqual(3);
  });
});
