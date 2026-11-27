import React, { useState } from 'react';
import { Download, Info } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { computeRegionalIndicators, computeRegionalTimeSeries, REGIONS, STRESS_FORMULAS } from '../services/api';
import { exportRegionalIndicatorsCsv } from '../services/exporters';
import {
  DisplayLayerKey,
  GridCellSelection,
  MapViewportState,
  ScenarioKey,
} from '../types/climate';
import {
  computeDifferenceGrid,
  computeSymmetricDivergingScale,
  extractDisplayGrid,
  getDisplayLayer,
  getStateFrameForDay,
} from '../utils/climateDisplay';
import { ForecastMap } from '../components/ForecastMap';
import { ForecastPlaybackControls } from '../components/ForecastPlaybackControls';
import { RegionalImpactTable } from '../components/RegionalImpactTable';
import { EmptyState } from '../components/EmptyState';

interface ImpactExplorerPageProps {
  normalRollout: number[][][][] | null;
  perturbedRollout: number[][][][] | null;
  dayIdx: number;
  onChangeDay: (d: number) => void;
  scenario: ScenarioKey;
  layerKey: DisplayLayerKey;
  selectedRegion: string;
  onSelectRegion: (r: string) => void;
  selectedCell: GridCellSelection | null;
  onSelectCell: (c: GridCellSelection | null) => void;
  viewport: MapViewportState;
  onChangeViewport: (v: MapViewportState) => void;
  reducedMotion: boolean;
  showGeoOverlay: boolean;
  showGridLines: boolean;
}

export const ImpactExplorerPage: React.FC<ImpactExplorerPageProps> = ({
  normalRollout,
  perturbedRollout,
  dayIdx,
  onChangeDay,
  scenario,
  layerKey,
  selectedRegion,
  onSelectRegion,
  selectedCell,
  onSelectCell,
  viewport,
  onChangeViewport,
  reducedMotion,
  showGeoOverlay,
  showGridLines,
}) => {
  const [horizonScope, setHorizonScope] = useState<'all' | 'day'>('all');

  if (!normalRollout) {
    return (
      <EmptyState
        title="No Active Simulation"
        description="Run a simulation in Overview or Forecast Studio to compute regional model-derived impact indicators."
      />
    );
  }

  const safeDay = Math.max(0, Math.min(dayIdx, normalRollout.length - 1));
  const layer = getDisplayLayer(layerKey);
  const indicators = computeRegionalIndicators(
    normalRollout,
    perturbedRollout,
    horizonScope === 'day' ? safeDay : null,
  );
  const regionMeta = REGIONS.find((r) => r.name === selectedRegion) ?? REGIONS[0];
  const selectedInd = indicators.find((r) => r.region === regionMeta.name) ?? indicators[0];
  const regionalRainSeries = computeRegionalTimeSeries(
    normalRollout,
    perturbedRollout,
    1,
    regionMeta.box,
    null,
  );

  const primeFrame = getStateFrameForDay(normalRollout, safeDay);
  const pertFrame = perturbedRollout ? getStateFrameForDay(perturbedRollout, safeDay) : null;
  const mapGrid =
    primeFrame && pertFrame
      ? computeDifferenceGrid(
          extractDisplayGrid(pertFrame, 'tp'),
          extractDisplayGrid(primeFrame, 'tp'),
        )
      : primeFrame
      ? extractDisplayGrid(primeFrame, layer.key)
      : normalRollout[safeDay][1];
  const diffScale = pertFrame ? computeSymmetricDivergingScale(mapGrid) : null;

  return (
    <div className="space-y-6">
      <h2 className="sr-only">Regional Climate Impact Controls and Summary</h2>

      {/* Scientific Caveat + Horizon Toggle + CSV Export */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-500/30 bg-amber-950/20 px-4 py-3 text-xs text-amber-200">
        <div className="flex items-start gap-2.5">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" aria-hidden="true" />
          <div>
            <span className="font-semibold">Scientific Caveat:</span> All regional statistics below
            are exploratory, 1°×1° model-derived indicators comparing{' '}
            <strong>Prime vs Multiverse ({scenario})</strong>. They are <strong>not</strong>{' '}
            validated flood warnings, crop-yield losses, disaster predictions, or medical heat
            advisories.
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-lg border border-slate-700 bg-slate-950 p-0.5">
            <button
              type="button"
              onClick={() => setHorizonScope('all')}
              className={`rounded-md px-2.5 py-1 text-[11px] ${
                horizonScope === 'all' ? 'bg-cyan-500/20 text-cyan-300' : 'text-slate-400'
              }`}
            >
              10-Day Aggregate
            </button>
            <button
              type="button"
              onClick={() => setHorizonScope('day')}
              className={`rounded-md px-2.5 py-1 text-[11px] ${
                horizonScope === 'day' ? 'bg-cyan-500/20 text-cyan-300' : 'text-slate-400'
              }`}
            >
              Day {safeDay + 1} Only
            </button>
          </div>
          <button
            type="button"
            onClick={() => exportRegionalIndicatorsCsv(indicators, scenario)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-800"
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            Export CSV
          </button>
        </div>
      </div>

      {/* Synchronized Forecast Day Selector for Impact Inspection */}
      <ForecastPlaybackControls
        dayIdx={safeDay}
        maxDayIdx={normalRollout.length - 1}
        allowD0={false}
        onChangeDay={onChangeDay}
        reducedMotion={reducedMotion}
        compact
      />

      {/* Selected Region Prime vs Multiverse Summary Cards */}
      {selectedInd && (
        <section
          aria-label="Selected region impact summary"
          className="grid grid-cols-2 gap-3 sm:grid-cols-4"
        >
          <div className="rounded-xl border border-slate-800/90 bg-navy-900/80 p-3.5 text-xs">
            <div className="text-[11px] text-slate-400">
              {selectedInd.region} · Rainfall ({horizonScope === 'day' ? `Day ${safeDay + 1}` : '10d Mean'})
            </div>
            <div className="mt-1 font-mono text-sm font-semibold text-cyan-300">
              Prime: {selectedInd.normalMeanTp.toFixed(2)} mm/d
            </div>
            {perturbedRollout && (
              <div className="font-mono text-[11px] text-amber-300">
                Multiverse: {selectedInd.perturbedMeanTp.toFixed(2)} mm/d (
                {selectedInd.deltaTp >= 0 ? '+' : ''}
                {selectedInd.deltaTp.toFixed(3)})
              </div>
            )}
          </div>

          <div className="rounded-xl border border-slate-800/90 bg-navy-900/80 p-3.5 text-xs">
            <div className="text-[11px] text-slate-400">Temperature (2m)</div>
            <div className="mt-1 font-mono text-sm font-semibold text-amber-200">
              Prime: {selectedInd.normalMeanT2mC.toFixed(1)} °C
            </div>
            {perturbedRollout && (
              <div className="font-mono text-[11px] text-slate-300">
                Multiverse: {selectedInd.perturbedMeanT2mC.toFixed(1)} °C (Δ{' '}
                {selectedInd.deltaT2m >= 0 ? '+' : ''}
                {selectedInd.deltaT2m.toFixed(2)} °C)
              </div>
            )}
          </div>

          <div className="rounded-xl border border-slate-800/90 bg-navy-900/80 p-3.5 text-xs">
            <div className="text-[11px] text-slate-400">Column Moisture (TCWV)</div>
            <div className="mt-1 font-mono text-sm font-semibold text-emerald-300">
              Prime: {selectedInd.normalMeanTcwv.toFixed(1)} kg/m²
            </div>
            {perturbedRollout && (
              <div className="font-mono text-[11px] text-slate-300">
                Multiverse: {selectedInd.perturbedMeanTcwv.toFixed(1)} kg/m² (Δ{' '}
                {selectedInd.deltaTcwv >= 0 ? '+' : ''}
                {selectedInd.deltaTcwv.toFixed(2)} kg/m²)
              </div>
            )}
          </div>

          <div className="rounded-xl border border-slate-800/90 bg-navy-900/80 p-3.5 text-xs">
            <div className="text-[11px] text-slate-400">Wind Exposure (|V|)</div>
            <div className="mt-1 font-mono text-sm font-semibold text-teal-300">
              Prime: {selectedInd.normalMeanWind.toFixed(1)} m/s ({selectedInd.normalStrongWindCells ?? 0} strong)
            </div>
            {perturbedRollout && (
              <div className="font-mono text-[11px] text-slate-300">
                Multiverse: {selectedInd.perturbedMeanWind.toFixed(1)} m/s (Δ{' '}
                {selectedInd.deltaWind >= 0 ? '+' : ''}
                {selectedInd.deltaWind.toFixed(2)} m/s)
              </div>
            )}
          </div>
        </section>
      )}

      {/* Formula Transparency & Indicator Distinguishing Bar */}
      <div className="space-y-3 rounded-xl border border-slate-800/90 bg-navy-900/75 p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-xs font-semibold text-white">
            Regional Monsoon Stress Formula Definitions
          </h3>
          <div className="flex flex-wrap gap-1.5 text-[10px]">
            <span className="rounded-full border border-cyan-500/40 bg-cyan-500/10 px-2 py-0.5 text-cyan-300">
              Prime Rollout
            </span>
            {perturbedRollout && (
              <span className="rounded-full border border-amber-500/40 bg-amber-500/10 px-2 py-0.5 text-amber-300">
                Multiverse ({scenario})
              </span>
            )}
            <span className="rounded-full border border-violet-500/40 bg-violet-500/10 px-2 py-0.5 text-violet-300">
              Derived / Unvalidated Proxy
            </span>
          </div>
        </div>
        <div className="grid grid-cols-1 gap-2 md:grid-cols-2 lg:grid-cols-4">
          {STRESS_FORMULAS.map((f) => (
            <div key={f.id} className="rounded-lg border border-slate-800 bg-slate-950/70 p-2.5 text-[11px]">
              <div className="mb-1 flex items-center justify-between gap-1">
                <span className="font-semibold text-slate-200">{f.title}</span>
              </div>
              <p className="font-mono text-[10px] text-slate-400">{f.formula}</p>
            </div>
          ))}
        </div>
      </div>

      {/* Region Pills */}
      <div className="flex flex-wrap gap-2">
        {REGIONS.map((r) => (
          <button
            key={r.name}
            type="button"
            onClick={() => onSelectRegion(r.name)}
            className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition ${
              selectedRegion === r.name
                ? 'border-emerald-400/60 bg-emerald-500/15 text-emerald-200'
                : 'border-slate-800 bg-navy-900/70 text-slate-400 hover:text-slate-200'
            }`}
          >
            {r.name}
          </button>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <ForecastMap
          title={`Selected Region Highlight: ${regionMeta.name} (Day ${safeDay + 1})`}
          subtitle={regionMeta.focus}
          grid={mapGrid}
          unit={pertFrame ? 'mm/day' : layer.unit}
          digits={pertFrame ? 3 : layer.digits}
          palette={pertFrame ? 'diverging' : layer.palette}
          diverging={Boolean(pertFrame)}
          forcedScale={diffScale ? { min: diffScale.min, max: diffScale.max } : null}
          scaleLabel={pertFrame ? 'Difference = Multiverse − Prime Rainfall (mm/day)' : undefined}
          viewport={viewport}
          onChangeViewport={onChangeViewport}
          regionBox={regionMeta.box}
          selectedCell={selectedCell}
          onSelectCell={(c) => onSelectCell(c)}
          showGeoOverlay={showGeoOverlay}
          showGridLines={showGridLines}
        />

        <div className="rounded-xl border border-slate-800/90 bg-navy-900/80 p-4">
          <h3 className="mb-1 text-sm font-semibold text-white">
            {regionMeta.name} — Daily Mean Rainfall Trajectory (mm/day)
          </h3>
          <p className="mb-3 text-[11px] text-slate-400">{regionMeta.focus}</p>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={regionalRainSeries}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="label" stroke="#94a3b8" fontSize={11} />
                <YAxis stroke="#94a3b8" fontSize={11} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 11 }}
                />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="normalValue" name="Prime Rain (mm/d)" fill="#38bdf8" radius={[3, 3, 0, 0]} />
                {perturbedRollout && (
                  <Bar
                    dataKey="perturbedValue"
                    name="Multiverse Rain (mm/d)"
                    fill="#f59e0b"
                    radius={[3, 3, 0, 0]}
                  />
                )}
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <RegionalImpactTable
        indicators={indicators}
        hasPerturbation={perturbedRollout !== null}
        selectedRegion={selectedRegion}
        onSelectRegion={onSelectRegion}
      />
    </div>
  );
};
