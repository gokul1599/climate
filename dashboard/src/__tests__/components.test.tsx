import React, { useState } from 'react';
import { act, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ForecastPlaybackControls } from '../components/ForecastPlaybackControls';
import { GridCellInspector } from '../components/GridCellInspector';
import { NotificationToast } from '../components/NotificationToast';
import { ScenarioComparison } from '../components/ScenarioComparison';
import { OverviewPage } from '../pages/OverviewPage';
import { DEFAULT_CUSTOM_PERT, SCENARIOS } from '../services/api';
import { getDisplayLayer } from '../utils/climateDisplay';

// Polyfill ResizeObserver for Recharts inside jsdom
class MockResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
}
(globalThis as unknown as { ResizeObserver: typeof ResizeObserver }).ResizeObserver =
  MockResizeObserver as unknown as typeof ResizeObserver;

function makeRollout(steps = 10, tempOffsetK = 0, rainBase = 3.0): number[][][][] {
  return Array.from({ length: steps }, (_, d) => [
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => 300.15 + tempOffsetK + d * 0.2)),
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => rainBase + d * 0.5)),
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => 4.0)),
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => 3.0)),
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => 101000)),
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => 44.0)),
  ]);
}

describe('ForecastPlaybackControls', () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  it('supports Prev/Next, Play/Pause, 1x/2x/4x, stops at D10, pauses on simulation, and cleans up timers', () => {
    const onChangeDay = vi.fn();
    function Harness({ simulating = false }: { simulating?: boolean }) {
      const [day, setDay] = useState(7);
      return (
        <ForecastPlaybackControls
          dayIdx={day}
          maxDayIdx={9}
          allowD0
          isSimulating={simulating}
          onChangeDay={(next) => {
            onChangeDay(next);
            setDay(next);
          }}
        />
      );
    }

    const { rerender, unmount } = render(<Harness />);
    expect(screen.getByText(/Forecast Day 8 of 10/i)).toBeInTheDocument();

    // Previous / Next
    fireEvent.click(screen.getByRole('button', { name: 'Previous day' }));
    expect(onChangeDay).toHaveBeenLastCalledWith(6);
    fireEvent.click(screen.getByRole('button', { name: 'Next day' }));
    expect(onChangeDay).toHaveBeenLastCalledWith(7);

    // Switch speed to 4x (300ms) and play cleanly to D10 and stop
    fireEvent.click(screen.getByRole('button', { name: '4×' }));
    fireEvent.click(screen.getByRole('button', { name: /Play/i }));

    act(() => {
      vi.advanceTimersByTime(310);
    });
    expect(onChangeDay).toHaveBeenLastCalledWith(8);

    act(() => {
      vi.advanceTimersByTime(310);
    });
    expect(onChangeDay).toHaveBeenLastCalledWith(9); // D10 reached -> auto stops!

    // Additional timer ticks must not overshoot D10
    act(() => {
      vi.advanceTimersByTime(1000);
    });
    expect(onChangeDay).toHaveBeenLastCalledWith(9);
    expect(screen.getByRole('button', { name: /Play/i })).toBeInTheDocument();

    // Verify new simulation cancels playback safely
    fireEvent.click(screen.getByRole('button', { name: /Play/i })); // rewinds D10 -> D1 and starts
    rerender(<Harness simulating={true} />);
    expect(screen.getByRole('button', { name: /Play/i })).toBeDisabled();

    // Unmount leaves zero active intervals
    unmount();
    expect(vi.getTimerCount()).toBe(0);
  });
});

describe('ScenarioComparison shared scales and viewport sync', () => {
  it('enforces identical Prime/Multiverse scales, symmetric difference scale, and synced zoom', () => {
    const prime = makeRollout(10, 0, 2.0);
    const multiverse = makeRollout(10, 4.0, 5.0);
    const onVp = vi.fn();

    function Wrapper() {
      const [vp, setVp] = useState({ zoom: 1, panX: 0, panY: 0 });
      return (
        <ScenarioComparison
          normalRollout={prime}
          perturbedRollout={multiverse}
          dayIdx={0}
          onChangeDay={() => {}}
          layer={getDisplayLayer('t2m')}
          scenario={SCENARIOS[1]}
          customPert={DEFAULT_CUSTOM_PERT}
          onChangeCustomPert={() => {}}
          onRunCustom={() => {}}
          selectedCell={null}
          onSelectCell={() => {}}
          viewport={vp}
          onChangeViewport={(next) => {
            onVp(next);
            setVp(next);
          }}
          showGeoOverlay={false}
          showGridLines={false}
        />
      );
    }

    const { container } = render(<Wrapper />);
    const regions = container.querySelectorAll('[data-scale-min][data-scale-max]');
    expect(regions.length).toBe(3);

    // Prime and Multiverse must have identical min/max scales
    expect(regions[0].getAttribute('data-scale-min')).toBe(regions[1].getAttribute('data-scale-min'));
    expect(regions[0].getAttribute('data-scale-max')).toBe(regions[1].getAttribute('data-scale-max'));

    // Difference map must be symmetric around zero
    const dMin = Number(regions[2].getAttribute('data-scale-min'));
    const dMax = Number(regions[2].getAttribute('data-scale-max'));
    expect(dMin).toBeCloseTo(-dMax, 4);

    // Zooming Prime synchronizes zoom on all three maps
    fireEvent.click(screen.getByRole('button', { name: /Zoom in 1\. Prime Forecast/i }));
    expect(onVp).toHaveBeenCalledWith({ zoom: 1.4, panX: 0, panY: 0 });
    expect(regions[0].getAttribute('data-zoom')).toBe('1.4');
    expect(regions[1].getAttribute('data-zoom')).toBe('1.4');
    expect(regions[2].getAttribute('data-zoom')).toBe('1.4');
  });
});

describe('GridCellInspector, OverviewPage & NotificationToast', () => {
  it('displays all 6 variables in display units and clears selection', () => {
    const roll = makeRollout(10, 0, 6.5);
    const onClear = vi.fn();
    render(
      <GridCellInspector
        selectedCell={{ latIdx: 12, lonIdx: 15, lat: 18.5, lon: 80.5 }}
        selectedRegion="Central India Monsoon Core"
        dayIdx={2}
        activeState3d={roll[2]}
        scenarioLabel="Prime"
        onClearCell={onClear}
      />,
    );
    expect(screen.getByText(/18\.5°N, 80\.5°E/i)).toBeInTheDocument();
    expect(screen.getByText(/27\.4 °C/)).toBeInTheDocument();
    expect(screen.getByText(/1010\.0 hPa/)).toBeInTheDocument();
    expect(screen.getByText(/5\.00 m\/s/)).toBeInTheDocument();
    expect(screen.getByText(/44\.0 kg\/m²/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Clear Selection/i }));
    expect(onClear).toHaveBeenCalled();
  });

  it('shows dynamic model metrics on Overview and graceful missing state when empty', () => {
    const roll = makeRollout(10, 0, 4.0);
    const { rerender } = render(
      <OverviewPage
        normalRollout={roll}
        perturbedRollout={null}
        activeWindow={null}
        dayIdx={0}
        onChangeDay={() => {}}
        layerKey="tp"
        onChangeLayer={() => {}}
        scenario="normal"
        onChangeScenario={() => {}}
        selectedRegion="Bay of Bengal"
        onSelectRegion={() => {}}
        selectedCell={null}
        onSelectCell={() => {}}
        viewport={{ zoom: 1, panX: 0, panY: 0 }}
        onChangeViewport={() => {}}
        modelName="MonsoonVerse-LocalResNet-v4"
        inferenceMs={50.2}
        backendHealthy={true}
        simStatus="success"
        savedTotal={7}
        recentRuns={[]}
        indicators={[]}
        loading={false}
        reducedMotion={false}
        showGeoOverlay={false}
        showGridLines={false}
        onRunNew={() => {}}
        onNavigate={() => {}}
      />,
    );
    expect(screen.getAllByText(/MonsoonVerse-LocalResNet-v4/i).length).toBeGreaterThanOrEqual(2);
    expect(screen.getAllByText(/27\.0 °C/).length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText(/4\.00 mm\/day/).length).toBeGreaterThanOrEqual(1);

    rerender(
      <OverviewPage
        normalRollout={null}
        perturbedRollout={null}
        activeWindow={null}
        dayIdx={0}
        onChangeDay={() => {}}
        layerKey="tp"
        onChangeLayer={() => {}}
        scenario="normal"
        onChangeScenario={() => {}}
        selectedRegion="Bay of Bengal"
        onSelectRegion={() => {}}
        selectedCell={null}
        onSelectCell={() => {}}
        viewport={{ zoom: 1, panX: 0, panY: 0 }}
        onChangeViewport={() => {}}
        modelName={null}
        inferenceMs={null}
        backendHealthy={false}
        simStatus="empty"
        savedTotal={0}
        recentRuns={[]}
        indicators={[]}
        loading={false}
        reducedMotion={false}
        showGeoOverlay={false}
        showGridLines={false}
        onRunNew={() => {}}
        onNavigate={() => {}}
      />,
    );
    expect(screen.getByText(/Atmospheric Summary Unavailable/i)).toBeInTheDocument();
  });

  it('announces simulation completion via accessible notification region', () => {
    const onDismiss = vi.fn();
    render(
      <NotificationToast
        notification={{
          id: 1,
          kind: 'success',
          title: 'Simulation Complete: Warm Bay of Bengal',
          detail: '10 forecast days · MonsoonVerse-LocalResNet-v4 · 95.2 ms CPU inference',
        }}
        onDismiss={onDismiss}
      />,
    );
    expect(screen.getByRole('region', { name: 'Simulation Notifications' })).toBeInTheDocument();
    expect(screen.getAllByText(/Warm Bay of Bengal/).length).toBeGreaterThanOrEqual(1);
    fireEvent.click(screen.getByRole('button', { name: 'Close notification' }));
    expect(onDismiss).toHaveBeenCalled();
  });
});
