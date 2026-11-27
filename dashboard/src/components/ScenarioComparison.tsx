import React, { useState } from 'react';
import { FlaskConical, Sliders } from 'lucide-react';
import {
  CustomPerturbationConfig,
  DisplayLayerMeta,
  GridCellSelection,
  MapViewportState,
  ScenarioMeta,
} from '../types/climate';
import {
  computeDifferenceGrid,
  computeSharedScale,
  computeSymmetricDivergingScale,
  extractDisplayGrid,
  extractWindVectors,
} from '../utils/climateDisplay';
import { ForecastMap } from './ForecastMap';

interface ScenarioComparisonProps {
  normalRollout: number[][][][];
  perturbedRollout: number[][][][] | null;
  dayIdx: number;
  onChangeDay: (d: number) => void;
  layer: DisplayLayerMeta;
  scenario: ScenarioMeta;
  customPert: CustomPerturbationConfig;
  onChangeCustomPert: (cfg: CustomPerturbationConfig) => void;
  onRunCustom: () => void;
  loading?: boolean;
  selectedCell: GridCellSelection | null;
  onSelectCell: (c: GridCellSelection) => void;
  regionBox?: [number, number, number, number];
  viewport: MapViewportState;
  onChangeViewport: (v: MapViewportState) => void;
  showGeoOverlay: boolean;
  showGridLines: boolean;
  chartRef?: React.RefObject<HTMLDivElement>;
}

type CompareTab = 'all' | 'prime' | 'multiverse' | 'difference';

export const ScenarioComparison: React.FC<ScenarioComparisonProps> = ({
  normalRollout,
  perturbedRollout,
  dayIdx,
  onChangeDay,
  layer,
  scenario,
  customPert,
  onChangeCustomPert,
  onRunCustom,
  loading = false,
  selectedCell,
  onSelectCell,
  regionBox,
  viewport,
  onChangeViewport,
  showGeoOverlay,
  showGridLines,
  chartRef,
}) => {
  const [mobileTab, setMobileTab] = useState<CompareTab>('all');

  const safeDay = Math.max(0, Math.min(dayIdx, normalRollout.length - 1));
  const activeBox: [number, number, number, number] | undefined =
    scenario.key === 'custom'
      ? [customPert.latMin, customPert.latMax, customPert.lonMin, customPert.lonMax]
      : scenario.box;

  const primeState = normalRollout[safeDay];
  const pertState = perturbedRollout ? perturbedRollout[safeDay] : null;

  const primeGrid = extractDisplayGrid(primeState, layer.key);
  const multiverseGrid = pertState ? extractDisplayGrid(pertState, layer.key) : null;
  const diffGrid = multiverseGrid ? computeDifferenceGrid(multiverseGrid, primeGrid) : null;

  const sharedScale = computeSharedScale(primeGrid, multiverseGrid);
  const diffScale = diffGrid ? computeSymmetricDivergingScale(diffGrid) : null;

  const primeWind = layer.key === 'wind' ? extractWindVectors(primeState, 3) : null;
  const pertWind = layer.key === 'wind' && pertState ? extractWindVectors(pertState, 3) : null;

  // Compute spatial response energy across key lead days (1, 4, 8, 10) in display units
  const leadSnapshots = [0, 3, 7, 9]
    .filter((d) => d < normalRollout.length)
    .map((d) => {
      if (!perturbedRollout) {
        return { day: d + 1, meanAbsDiff: 0, maxAbsDiff: 0, activeCells: 0 };
      }
      const nGrid = extractDisplayGrid(normalRollout[d], layer.key);
      const pGrid = extractDisplayGrid(perturbedRollout[d], layer.key);
      let sumAbs = 0;
      let maxAbs = 0;
      let active = 0;
      for (let i = 0; i < 32; i++) {
        for (let j = 0; j < 36; j++) {
          const diff = Math.abs(pGrid[i][j] - nGrid[i][j]);
          sumAbs += diff;
          if (diff > maxAbs) maxAbs = diff;
          if (diff > 1e-3) active++;
        }
      }
      return {
        day: d + 1,
        meanAbsDiff: sumAbs / (32 * 36),
        maxAbsDiff: maxAbs,
        activeCells: active,
      };
    });

  const handleResetCustomRegion = () => {
    onChangeCustomPert({
      ...customPert,
      latMin: 12,
      latMax: 22,
      lonMin: 74,
      lonMax: 84,
    });
  };

  const tabOptions: { id: CompareTab; label: string }[] = [
    { id: 'all', label: 'All Maps' },
    { id: 'prime', label: 'Prime' },
    { id: 'multiverse', label: 'Multiverse' },
    { id: 'difference', label: 'Difference' },
  ];

  const handleTabKeyDown = (e: React.KeyboardEvent, idx: number) => {
    const enabledTabs = perturbedRollout ? tabOptions : tabOptions.slice(0, 2);
    if (e.key === 'ArrowRight') {
      e.preventDefault();
      setMobileTab(enabledTabs[(idx + 1) % enabledTabs.length].id);
    } else if (e.key === 'ArrowLeft') {
      e.preventDefault();
      setMobileTab(enabledTabs[(idx - 1 + enabledTabs.length) % enabledTabs.length].id);
    }
  };

  return (
    <div className="space-y-4">
      {dayIdx < 0 && (
        <div className="rounded-lg border border-amber-500/35 bg-amber-950/25 px-3 py-2 text-[11px] text-amber-200">
          D0 is the unperturbed initialization input state. Comparison panels below display Forecast
          Day 1 rollout trajectories.
        </div>
      )}

      {scenario.key === 'custom' && (
        <div className="rounded-xl border border-amber-500/30 bg-amber-950/20 p-4">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Sliders className="h-4 w-4 text-amber-400" aria-hidden="true" />
              <h3 className="text-xs font-semibold text-amber-200 sm:text-sm">
                Custom Shock Builder (Physical Units on Latest Input State)
              </h3>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={handleResetCustomRegion}
                className="rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-200 hover:bg-slate-800"
              >
                Reset Region
              </button>
              <button
                type="button"
                onClick={onRunCustom}
                disabled={loading}
                className="rounded-lg bg-amber-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-amber-400 disabled:opacity-50"
              >
                {loading ? 'Running...' : 'Simulate Custom Shock'}
              </button>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-4 lg:grid-cols-7">
            {(
              [
                ['Lat Min (°N)', 'latMin', 6.5, 35],
                ['Lat Max (°N)', 'latMax', 8, 37.5],
                ['Lon Min (°E)', 'lonMin', 65.5, 98],
                ['Lon Max (°E)', 'lonMax', 68, 100.5],
                ['Δ t2m (°C/K)', 'deltaT2mK', -5, 5],
                ['Δ tcwv (%)', 'deltaTcwvPct', -30, 30],
                ['Δ Wind (%)', 'deltaWindPct', -60, 40],
              ] as const
            ).map(([lbl, key, minV, maxV]) => (
              <label key={key} className="block">
                <span className="mb-1 block text-[10px] text-slate-400">{lbl}</span>
                <input
                  type="number"
                  step="0.5"
                  min={minV}
                  max={maxV}
                  value={customPert[key]}
                  onChange={(e) =>
                    onChangeCustomPert({ ...customPert, [key]: Number(e.target.value) })
                  }
                  className="w-full rounded border border-slate-700 bg-slate-950 px-2 py-1 text-xs text-slate-100"
                />
              </label>
            ))}
          </div>
        </div>
      )}

      {/* Responsive Comparison Tabs (tablet & mobile quick view switcher) */}
      {perturbedRollout && (
        <div className="flex flex-wrap items-center justify-between gap-2 xl:hidden">
          <div
            role="tablist"
            aria-label="Scenario map comparison views"
            className="inline-flex rounded-lg border border-slate-800 bg-slate-950 p-0.5 text-xs"
          >
            {tabOptions.map((t, idx) => {
              const selected = mobileTab === t.id;
              return (
                <button
                  key={t.id}
                  type="button"
                  role="tab"
                  aria-selected={selected}
                  onKeyDown={(e) => handleTabKeyDown(e, idx)}
                  onClick={() => setMobileTab(t.id)}
                  className={`rounded-md px-2.5 py-1 text-[11px] font-medium transition-colors ${
                    selected
                      ? 'border-b-2 border-cyan-400 bg-cyan-500/15 text-cyan-200'
                      : 'text-slate-400 hover:text-slate-200'
                  }`}
                >
                  {t.label}
                </button>
              );
            })}
          </div>
          <span className="text-[10px] text-slate-400">
            Shared scale: {sharedScale.min.toFixed(layer.digits)}..{sharedScale.max.toFixed(layer.digits)}{' '}
            {layer.unit} · Synced zoom {viewport.zoom.toFixed(1)}×
          </span>
        </div>
      )}

      {/* Synchronized Scale Banner on Desktop */}
      {perturbedRollout && (
        <div className="hidden flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800/80 bg-slate-950/60 px-3 py-1.5 text-[11px] text-slate-300 xl:flex">
          <span>
            <strong className="text-cyan-300">Synchronized Prime / Multiverse Scale:</strong>{' '}
            {sharedScale.min.toFixed(layer.digits)} to {sharedScale.max.toFixed(layer.digits)}{' '}
            {layer.unit} (equal palette bounds)
          </span>
          <span>
            <strong>Difference = Multiverse − Prime</strong> · Shared Viewport Zoom:{' '}
            {viewport.zoom.toFixed(1)}×
          </span>
        </div>
      )}

      {/* Three Coordinated Maps */}
      <div
        ref={chartRef}
        className={`grid grid-cols-1 gap-4 ${
          perturbedRollout && mobileTab === 'all' ? 'xl:grid-cols-3' : 'xl:grid-cols-1'
        }`}
      >
        {(mobileTab === 'all' || mobileTab === 'prime') && (
          <ForecastMap
            title={`1. Prime Forecast — Day ${safeDay + 1} (${layer.shortLabel})`}
            subtitle="Unperturbed baseline rollout"
            grid={primeGrid}
            unit={layer.unit}
            digits={layer.digits}
            palette={layer.palette}
            forcedScale={perturbedRollout ? sharedScale : null}
            windVectors={primeWind}
            viewport={viewport}
            onChangeViewport={onChangeViewport}
            regionBox={regionBox}
            selectedCell={selectedCell}
            onSelectCell={onSelectCell}
            showGeoOverlay={showGeoOverlay}
            showGridLines={showGridLines}
            compact={Boolean(perturbedRollout)}
          />
        )}
        {multiverseGrid && (mobileTab === 'all' || mobileTab === 'multiverse') && (
          <ForecastMap
            title={`2. Multiverse (${scenario.label}) — Day ${safeDay + 1}`}
            subtitle={scenario.isOfficial ? 'Official perturbation preset' : 'Experimental shock'}
            grid={multiverseGrid}
            unit={layer.unit}
            digits={layer.digits}
            palette={layer.palette}
            forcedScale={sharedScale}
            windVectors={pertWind}
            viewport={viewport}
            onChangeViewport={onChangeViewport}
            scenarioBox={activeBox}
            regionBox={regionBox}
            selectedCell={selectedCell}
            onSelectCell={onSelectCell}
            showGeoOverlay={showGeoOverlay}
            showGridLines={showGridLines}
            compact
          />
        )}
        {diffGrid && diffScale && (mobileTab === 'all' || mobileTab === 'difference') && (
          <ForecastMap
            title={`3. Difference (Multiverse − Prime) — Day ${safeDay + 1}`}
            subtitle="Symmetric zero-centered delta · Amber box shows shock zone"
            grid={diffGrid}
            unit={layer.unit}
            digits={layer.diffDigits}
            palette="diverging"
            diverging
            forcedScale={{ min: diffScale.min, max: diffScale.max }}
            scaleLabel={`Difference = Multiverse − Prime (${layer.unit}) [−${diffScale.extent.toFixed(
              layer.diffDigits,
            )}, +${diffScale.extent.toFixed(layer.diffDigits)}]`}
            viewport={viewport}
            onChangeViewport={onChangeViewport}
            scenarioBox={activeBox}
            regionBox={regionBox}
            selectedCell={selectedCell}
            onSelectCell={onSelectCell}
            showGeoOverlay={showGeoOverlay}
            showGridLines={showGridLines}
            compact
          />
        )}
      </div>

      {/* Day 1 / 4 / 8 / 10 Propagation Diagnostics */}
      <div className="rounded-xl border border-slate-800/90 bg-navy-900/80 p-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <FlaskConical className="h-4 w-4 text-amber-400" aria-hidden="true" />
            <h3 className="text-xs font-semibold text-slate-100 sm:text-sm">
              Spatial Ripple &amp; Lead-Day Diagnostics ({layer.shortLabel})
            </h3>
          </div>
          <span className="text-[11px] text-slate-400">
            Select Day 1, 4, 8, or 10 to inspect temporal propagation
          </span>
        </div>

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {leadSnapshots.map((s) => (
            <button
              key={s.day}
              type="button"
              onClick={() => onChangeDay(s.day - 1)}
              className={`rounded-lg border p-3 text-left transition ${
                safeDay === s.day - 1
                  ? 'border-cyan-500/60 bg-cyan-500/10'
                  : 'border-slate-800 bg-slate-950/70 hover:border-slate-700'
              }`}
            >
              <div className="text-xs font-semibold text-slate-200">Day {s.day}</div>
              <div className="mt-1 text-[11px] text-slate-400">
                Max |Δ|:{' '}
                <span className="font-mono text-amber-300">
                  {s.maxAbsDiff.toFixed(layer.diffDigits)}
                </span>{' '}
                {layer.unit}
              </div>
              <div className="text-[11px] text-slate-400">
                Mean |Δ|:{' '}
                <span className="font-mono text-cyan-300">
                  {s.meanAbsDiff.toFixed(layer.diffDigits)}
                </span>{' '}
                {layer.unit}
              </div>
              <div className="text-[11px] text-slate-400">Active cells (&gt;1e-3): {s.activeCells}/1152</div>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
};
