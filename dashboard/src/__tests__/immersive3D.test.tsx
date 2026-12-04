import React, { createRef } from 'react';
import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { AnimatedNumber } from '../components/AnimatedNumber';
import { samplePaletteColor } from '../components/MapLegend';
import { MetricCard } from '../components/MetricCard';
import { DATASET_LAT, DATASET_LON, LAND_SEA_MASK, OROGRAPHY_M } from '../data/gridMetadata';
import { ForecastStudioPage } from '../pages/ForecastStudioPage';
import { OverviewPage } from '../pages/OverviewPage';
import { SCENARIOS } from '../services/api';
import type { SampleWindow } from '../types/climate';

class MockResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
}
(globalThis as unknown as { ResizeObserver: typeof ResizeObserver }).ResizeObserver =
  MockResizeObserver as unknown as typeof ResizeObserver;

function makeState3d(tempK = 300.15, rainMm = 5.5, u = 4.0, v = 3.0): number[][][] {
  return [
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => tempK)),
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => rainMm)),
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => u)),
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => v)),
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => 101200)),
    Array.from({ length: 32 }, () => Array.from({ length: 36 }, () => 45.0)),
  ];
}

function makeRollout(steps = 10, tempK = 300.15, rainMm = 5.5): number[][][][] {
  return Array.from({ length: steps }, () => makeState3d(tempK, rainMm));
}

const TEST_WINDOWS: SampleWindow[] = [
  {
    id: 0,
    label: 'Monsoon Jul',
    init_states: [makeState3d(), makeState3d(), makeState3d()],
    doy_sincos: [0.0, 1.0],
  },
];

describe('Refined 2D Dashboard & Silverglass Design System', () => {
  it('bundles valid 32x36 static terrain and land-sea mask metadata', () => {
    expect(DATASET_LAT).toHaveLength(32);
    expect(DATASET_LON).toHaveLength(36);
    expect(LAND_SEA_MASK).toHaveLength(32);
    expect(OROGRAPHY_M).toHaveLength(32);

    let maxElev = -Infinity;
    for (let i = 0; i < 32; i++) {
      expect(LAND_SEA_MASK[i]).toHaveLength(36);
      expect(OROGRAPHY_M[i]).toHaveLength(36);
      for (let j = 0; j < 36; j++) {
        expect(Number.isFinite(LAND_SEA_MASK[i][j])).toBe(true);
        expect(LAND_SEA_MASK[i][j]).toBeGreaterThanOrEqual(0);
        expect(LAND_SEA_MASK[i][j]).toBeLessThanOrEqual(1);
        expect(Number.isFinite(OROGRAPHY_M[i][j])).toBe(true);
        if (OROGRAPHY_M[i][j] > maxElev) maxElev = OROGRAPHY_M[i][j];
      }
    }
    expect(maxElev).toBeGreaterThan(2000);
  });

  it('uses distinct scientific color scales across climate layers rather than uniform lime', () => {
    const highColors = (['thermal', 'precip', 'wind', 'moisture', 'pressure', 'diverging'] as const).map(
      (p) => samplePaletteColor(0.95, p),
    );
    expect(new Set(highColors).size).toBe(6);
    // Symmetric diverging negative and positive extremes must differ around ink neutral midpoint
    expect(samplePaletteColor(0, 'diverging')).not.toBe(samplePaletteColor(1, 'diverging'));
  });

  it('ForecastStudioPage opens directly in 2D without 3D controls and supports all spatial layers + Δ mode', () => {
    const prime = makeRollout(10, 300.15, 6.25);
    const pert = makeRollout(10, 302.15, 11.75);
    const onChangeLayer = vi.fn();

    render(
      <ForecastStudioPage
        windows={TEST_WINDOWS}
        windowIdx={0}
        onChangeWindow={() => {}}
        layerKey="tp"
        onChangeLayer={onChangeLayer}
        scenario="warm_ocean"
        scenarioMeta={SCENARIOS[1]}
        onChangeScenario={() => {}}
        dayIdx={2}
        onChangeDay={() => {}}
        normalRollout={prime}
        perturbedRollout={pert}
        loading={false}
        reducedMotion={true}
        dbConnected={false}
        selectedRegion="Bay of Bengal"
        onSelectRegion={() => {}}
        selectedCell={null}
        onSelectCell={() => {}}
        viewport={{ zoom: 1, panX: 0, panY: 0 }}
        onChangeViewport={() => {}}
        showGeoOverlay={true}
        showGridLines={false}
        onRun={() => {}}
        onReset={() => {}}
        onOpenSave={() => {}}
        onOpenExport={() => {}}
        chartRef={createRef<HTMLDivElement>()}
        modelName="MonsoonVerse-LocalResNet-v4"
      />,
    );

    // Zero 3D toggles, WebGL fallbacks, or 3D camera controls present
    expect(screen.queryByRole('button', { name: /3D Field/i })).not.toBeInTheDocument();
    expect(screen.queryByText(/WebGL 3D context is unavailable/i)).not.toBeInTheDocument();

    // Opens directly into 2D Lambert Conformal Conic map with Min/Mean/Max legend
    expect(screen.getAllByTestId('india-map-svg').length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText(/Mean 6\.25/i).length).toBeGreaterThanOrEqual(1);

    // Core 2D spatial layer pills trigger parent layer changes
    fireEvent.click(screen.getByRole('button', { name: /Temperature/i }));
    expect(onChangeLayer).toHaveBeenCalledWith('t2m');

    // Difference mode button switches directly to symmetric diverging Prime vs Multiverse Δ map
    fireEvent.click(screen.getByRole('button', { name: /Prime vs Multiverse Δ/i }));
    expect(screen.getByText(/Difference \(Multiverse − Prime\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Min -5\.50 mm\/day/i)).toBeInTheDocument();
    expect(screen.getAllByText(/Mean 5\.50/i).length).toBeGreaterThanOrEqual(1);
  });

  it('AnimatedNumber respects reducedMotion and formats tabular values cleanly', () => {
    const { rerender, unmount } = render(
      <AnimatedNumber value={27.46} decimals={1} suffix=" °C" reducedMotion />,
    );
    expect(screen.getByText('27.5 °C')).toBeInTheDocument();

    rerender(<AnimatedNumber value={31.2} decimals={2} prefix="Δ " suffix=" mm/day" reducedMotion />);
    expect(screen.getByText('Δ 31.20 mm/day')).toBeInTheDocument();
    unmount();
  });

  it('MetricCard renders semantic toggle button when interactive and static card otherwise', () => {
    const onClick = vi.fn();
    const { rerender } = render(
      <MetricCard label="Mean Rainfall" value="5.50 mm/day" active onClick={onClick} />,
    );
    const btn = screen.getByRole('button', { name: /Mean Rainfall/i });
    expect(btn).toHaveAttribute('aria-pressed', 'true');
    fireEvent.click(btn);
    expect(onClick).toHaveBeenCalledTimes(1);

    rerender(<MetricCard label="Static Card" value="42.0 kg/m²" />);
    expect(screen.queryByRole('button', { name: /Static Card/i })).not.toBeInTheDocument();
  });

  it('OverviewPage interactive KPI cards sync active spatial layer on click', () => {
    const onChangeLayer = vi.fn();
    const roll = makeRollout(10, 300.15, 5.5);

    render(
      <OverviewPage
        normalRollout={roll}
        perturbedRollout={null}
        activeWindow={null}
        dayIdx={0}
        onChangeDay={() => {}}
        layerKey="tp"
        onChangeLayer={onChangeLayer}
        scenario="normal"
        onChangeScenario={() => {}}
        selectedRegion="Bay of Bengal"
        onSelectRegion={() => {}}
        selectedCell={null}
        onSelectCell={() => {}}
        viewport={{ zoom: 1, panX: 0, panY: 0 }}
        onChangeViewport={() => {}}
        modelName="MonsoonVerse-LocalResNet-v4"
        inferenceMs={48.0}
        backendHealthy={true}
        simStatus="success"
        savedTotal={3}
        recentRuns={[]}
        indicators={[]}
        loading={false}
        reducedMotion={true}
        showGeoOverlay={false}
        showGridLines={false}
        onRunNew={() => {}}
        onNavigate={() => {}}
      />,
    );

    fireEvent.click(screen.getByRole('button', { name: /Temperature ·/i }));
    expect(onChangeLayer).toHaveBeenCalledWith('t2m');

    fireEvent.click(screen.getByRole('button', { name: /Atmospheric Moisture ·/i }));
    expect(onChangeLayer).toHaveBeenCalledWith('tcwv');
  });
});
