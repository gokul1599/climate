import React, { useState } from 'react';
import {
  Activity,
  BarChart3,
  CloudRain,
  Compass,
  Database,
  Droplets,
  FlaskConical,
  Grid,
  Layers,
  Map as MapIcon,
  Play,
  Thermometer,
  Wind,
} from 'lucide-react';
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  computeDomainDaySeries,
  REGIONS,
  SCENARIOS,
} from '../services/api';
import {
  DisplayLayerKey,
  GridCellSelection,
  MapViewportState,
  NavSection,
  RegionalIndicator,
  SampleWindow,
  SavedSimulationRun,
  ScenarioKey,
  SimulationStatusKind,
} from '../types/climate';
import {
  computeDifferenceGrid,
  computeOverviewAtmosphericSummary,
  computeSharedScale,
  computeSymmetricDivergingScale,
  DISPLAY_LAYERS,
  extractDisplayGrid,
  extractWindVectors,
  getDisplayLayer,
  getStateFrameForDay,
  interpretRainCategory,
  interpretWindCategory,
} from '../utils/climateDisplay';
import { ForecastMap } from '../components/ForecastMap';
import { ForecastPlaybackControls } from '../components/ForecastPlaybackControls';
import { GridCellInspector } from '../components/GridCellInspector';
import { MetricCard } from '../components/MetricCard';
import { EmptyState } from '../components/EmptyState';
import { LoadingSkeleton } from '../components/LoadingSkeleton';

interface OverviewPageProps {
  normalRollout: number[][][][] | null;
  perturbedRollout: number[][][][] | null;
  activeWindow: SampleWindow | null;
  dayIdx: number;
  onChangeDay: (d: number) => void;
  layerKey: DisplayLayerKey;
  onChangeLayer: (k: DisplayLayerKey) => void;
  scenario: ScenarioKey;
  onChangeScenario: (s: ScenarioKey) => void;
  selectedRegion: string;
  onSelectRegion: (r: string) => void;
  selectedCell: GridCellSelection | null;
  onSelectCell: (c: GridCellSelection | null) => void;
  viewport: MapViewportState;
  onChangeViewport: (v: MapViewportState) => void;
  modelName: string | null;
  inferenceMs: number | null;
  backendHealthy: boolean | null;
  simStatus: SimulationStatusKind;
  savedTotal: number;
  recentRuns: SavedSimulationRun[];
  indicators: RegionalIndicator[];
  loading: boolean;
  reducedMotion: boolean;
  showGeoOverlay: boolean;
  showGridLines: boolean;
  onRunNew: () => void;
  onNavigate: (sec: NavSection) => void;
}

export const OverviewPage: React.FC<OverviewPageProps> = ({
  normalRollout,
  perturbedRollout,
  activeWindow,
  dayIdx,
  onChangeDay,
  layerKey,
  onChangeLayer,
  scenario,
  onChangeScenario,
  selectedRegion,
  onSelectRegion,
  selectedCell,
  onSelectCell,
  viewport,
  onChangeViewport,
  modelName,
  inferenceMs,
  backendHealthy,
  simStatus,
  savedTotal,
  recentRuns,
  indicators,
  loading,
  reducedMotion,
  showGeoOverlay,
  showGridLines,
  onRunNew,
  onNavigate,
}) => {
  const [mapMode, setMapMode] = useState<'normal' | 'perturbed' | 'difference'>('normal');
  const [overviewScope, setOverviewScope] = useState<'india' | 'region'>('india');

  const layer = getDisplayLayer(layerKey);
  const scenarioMeta = SCENARIOS.find((s) => s.key === scenario) ?? SCENARIOS[0];
  const activeMode = mapMode !== 'normal' && !perturbedRollout ? 'normal' : mapMode;

  const activeRollout =
    activeMode === 'perturbed' && perturbedRollout ? perturbedRollout : normalRollout;
  const safeFrameDay = activeMode === 'normal' ? dayIdx : Math.max(0, dayIdx);

  const primeState3d = normalRollout
    ? getStateFrameForDay(normalRollout, safeFrameDay, activeWindow)
    : null;
  const activeState3d = activeRollout
    ? getStateFrameForDay(activeRollout, safeFrameDay, activeWindow)
    : null;

  const regionBox =
    overviewScope === 'region'
      ? REGIONS.find((r) => r.name === selectedRegion)?.box
      : undefined;

  const atmosphericSummary = activeState3d
    ? computeOverviewAtmosphericSummary(
        activeState3d,
        overviewScope === 'region' ? selectedRegion : null,
        selectedCell,
      )
    : null;

  const primeGrid = primeState3d ? extractDisplayGrid(primeState3d, layer.key) : null;
  const pertGrid =
    perturbedRollout && dayIdx >= 0
      ? extractDisplayGrid(perturbedRollout[Math.min(dayIdx, perturbedRollout.length - 1)], layer.key)
      : null;

  const activeGrid =
    primeGrid && activeMode === 'normal'
      ? primeGrid
      : pertGrid && activeMode === 'perturbed'
      ? pertGrid
      : primeGrid && pertGrid && activeMode === 'difference'
      ? computeDifferenceGrid(pertGrid, primeGrid)
      : primeGrid;

  const sharedScale =
    primeGrid && pertGrid && activeMode !== 'difference'
      ? computeSharedScale(primeGrid, pertGrid)
      : null;

  const diffScale =
    activeGrid && activeMode === 'difference'
      ? computeSymmetricDivergingScale(activeGrid)
      : null;

  const windVectors =
    layer.key === 'wind' && activeState3d && activeMode !== 'difference'
      ? extractWindVectors(activeState3d, 3)
      : null;

  const trendSeries = normalRollout
    ? computeDomainDaySeries(normalRollout, perturbedRollout, layer.key)
    : [];

  const horizonLabel =
    safeFrameDay < 0 ? 'D0 Input State (Unperturbed)' : `Forecast Day ${safeFrameDay + 1} of ${normalRollout?.length ?? 10}`;

  return (
    <div className="space-y-6">
      {/* Hero Banner with Spec Identity & Working Quick Actions */}
      <section className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-800/90 bg-gradient-to-r from-[#0b1426] to-[#0f1d36] p-5">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[11px] font-bold uppercase tracking-widest text-cyan-400">
              MONSOONVERSE
            </span>
            <span className="rounded-full border border-cyan-500/30 bg-cyan-500/10 px-2.5 py-0.5 font-mono text-[10px] text-cyan-200">
              Active Model: {modelName ?? 'Unavailable'}
            </span>
          </div>
          <h2 className="text-lg font-bold tracking-tight text-white sm:text-xl">
            One atmosphere. Multiple possible futures.
          </h2>
          <p className="max-w-2xl text-xs text-slate-300 sm:text-sm">
            An AI-powered digital twin of India&apos;s atmosphere. Explore forecasts and simulate
            alternate weather scenarios generated live on CPU from 3-day ERA5 initial states.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={onRunNew}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-lg bg-cyan-500 px-3.5 py-2 text-xs font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" aria-hidden="true" />
            {loading ? 'Running Simulation...' : 'Run New Simulation'}
          </button>
          <button
            type="button"
            onClick={() => onNavigate('forecast')}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900/80 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-slate-800"
          >
            <MapIcon className="h-3.5 w-3.5 text-cyan-400" aria-hidden="true" />
            Explore Forecast
          </button>
          <button
            type="button"
            onClick={() => onNavigate('scenarios')}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900/80 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-slate-800"
          >
            <FlaskConical className="h-3.5 w-3.5 text-amber-400" aria-hidden="true" />
            Create Alternate Scenario
          </button>
          <button
            type="button"
            onClick={() => onNavigate('performance')}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900/80 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-slate-800"
          >
            <BarChart3 className="h-3.5 w-3.5 text-emerald-400" aria-hidden="true" />
            Scientific Validation
          </button>
        </div>
      </section>

      {/* Priority 1: Live Model-Derived Atmospheric Weather Summary Cards */}
      <section aria-label="Live Model-Derived Atmospheric Summary" className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-sm font-semibold text-white">
              Atmospheric Weather Summary ({horizonLabel})
            </h3>
            <span className="rounded border border-slate-800 bg-slate-900 px-2 py-0.5 text-[10px] text-cyan-300">
              {activeMode === 'perturbed' ? `Multiverse (${scenarioMeta.label})` : 'Prime Baseline'}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex rounded-lg border border-slate-800 bg-slate-950 p-0.5 text-[11px]">
              <button
                type="button"
                onClick={() => {
                  onSelectCell(null);
                  setOverviewScope('india');
                }}
                className={`rounded-md px-2.5 py-1 ${
                  overviewScope === 'india' && !selectedCell
                    ? 'bg-cyan-500/20 text-cyan-200'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                India Grid Mean
              </button>
              <button
                type="button"
                onClick={() => {
                  onSelectCell(null);
                  setOverviewScope('region');
                }}
                className={`rounded-md px-2.5 py-1 ${
                  overviewScope === 'region' && !selectedCell
                    ? 'bg-emerald-500/20 text-emerald-200'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                Selected Region
              </button>
            </div>
            {overviewScope === 'region' && (
              <select
                value={selectedRegion}
                aria-label="Overview aggregation region"
                onChange={(e) => {
                  onSelectCell(null);
                  onSelectRegion(e.target.value);
                }}
                className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1 text-[11px] text-slate-200"
              >
                {REGIONS.map((r) => (
                  <option key={r.name} value={r.name}>
                    {r.name}
                  </option>
                ))}
              </select>
            )}
          </div>
        </div>

        {loading && !atmosphericSummary ? (
          <LoadingSkeleton heightClass="h-28" />
        ) : atmosphericSummary ? (
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <MetricCard
              label={`Temperature · ${horizonLabel}`}
              value={`${atmosphericSummary.temperatureC.toFixed(1)} °C`}
              sublabel={`${atmosphericSummary.scopeLabel} · Spatial Max ${atmosphericSummary.temperatureMaxC.toFixed(1)} °C`}
              accent="amber"
              icon={<Thermometer className="h-4 w-4" aria-hidden="true" />}
            />
            <MetricCard
              label={`Daily Rainfall · ${horizonLabel}`}
              value={`${atmosphericSummary.rainfallMmDay.toFixed(2)} mm/day`}
              sublabel={`${interpretRainCategory(atmosphericSummary.rainfallMmDay)} · Peak ${atmosphericSummary.rainfallMaxMmDay.toFixed(1)} mm/d (${atmosphericSummary.heavyRainCells} heavy cells)`}
              accent="cyan"
              icon={<CloudRain className="h-4 w-4" aria-hidden="true" />}
            />
            <MetricCard
              label={`10m Wind Speed · ${horizonLabel}`}
              value={`${atmosphericSummary.windSpeedMs.toFixed(1)} m/s`}
              sublabel={`${interpretWindCategory(atmosphericSummary.windSpeedMs)} · Toward ${atmosphericSummary.windCompassToward} (${atmosphericSummary.windDirectionDeg.toFixed(0)}°, max ${atmosphericSummary.windMaxMs.toFixed(1)} m/s)`}
              accent="emerald"
              icon={<Wind className="h-4 w-4" aria-hidden="true" />}
            />
            <MetricCard
              label={`Atmospheric Moisture · ${horizonLabel}`}
              value={`${atmosphericSummary.moistureKgM2.toFixed(1)} kg/m²`}
              sublabel={`${atmosphericSummary.scopeLabel} · Mean MSL ${atmosphericSummary.pressureHpa.toFixed(1)} hPa`}
              accent="cyan"
              icon={<Droplets className="h-4 w-4" aria-hidden="true" />}
            />
          </div>
        ) : (
          <EmptyState
            title="Atmospheric Summary Unavailable"
            description="No simulation rollout is loaded yet. Click Run New Simulation above to compute live physical weather summaries."
          />
        )}
      </section>

      {/* Preserved System Metadata Strip */}
      <section
        aria-label="Runtime and Model Metadata"
        className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 lg:grid-cols-6"
      >
        <MetricCard
          label="Backend & Model"
          value={backendHealthy ? 'Ready' : backendHealthy === false ? 'Offline' : 'Checking'}
          sublabel={modelName ?? 'Fetching status...'}
          accent={backendHealthy ? 'emerald' : 'rose'}
          icon={<Activity className="h-3.5 w-3.5" aria-hidden="true" />}
        />
        <MetricCard
          label="CPU Inference"
          value={inferenceMs !== null ? `${inferenceMs.toFixed(1)} ms` : '—'}
          sublabel={`Status: ${simStatus}`}
          accent="emerald"
          icon={<Compass className="h-3.5 w-3.5" aria-hidden="true" />}
        />
        <MetricCard
          label="Forecast Horizon"
          value="10 Days"
          sublabel="D0 input + D1–D10 rollout"
        />
        <MetricCard
          label="Spatial Grid"
          value="32 × 36"
          sublabel="1°×1° India domain"
          icon={<Grid className="h-3.5 w-3.5" aria-hidden="true" />}
        />
        <MetricCard
          label="Variables"
          value="6 + Wind"
          sublabel="°C, mm/d, m/s, hPa, kg/m²"
          icon={<Layers className="h-3.5 w-3.5" aria-hidden="true" />}
        />
        <MetricCard
          label="Saved Runs"
          value={String(savedTotal)}
          sublabel="Neon PostgreSQL"
          accent="amber"
          icon={<Database className="h-3.5 w-3.5" aria-hidden="true" />}
        />
      </section>

      {/* Interactive Map + Synchronized Playback Controls */}
      {loading && !normalRollout ? (
        <LoadingSkeleton heightClass="h-80" />
      ) : activeGrid ? (
        <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
          <div className="space-y-3 xl:col-span-2">
            <div className="space-y-3 rounded-xl border border-slate-800 bg-navy-900/70 p-3 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <select
                    value={layerKey}
                    onChange={(e) => onChangeLayer(e.target.value as DisplayLayerKey)}
                    aria-label="Overview climate layer"
                    className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-100"
                  >
                    {DISPLAY_LAYERS.map((l) => (
                      <option key={l.key} value={l.key}>
                        {l.label} ({l.unit})
                      </option>
                    ))}
                  </select>

                  <select
                    value={scenario}
                    disabled={loading}
                    onChange={(e) => onChangeScenario(e.target.value as ScenarioKey)}
                    aria-label="Overview scenario"
                    className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-100 disabled:opacity-50"
                  >
                    {SCENARIOS.map((s) => (
                      <option key={s.key} value={s.key}>
                        {s.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="inline-flex rounded-lg border border-slate-800 bg-slate-950 p-0.5">
                  {(['normal', 'perturbed', 'difference'] as const).map((m) => (
                    <button
                      key={m}
                      type="button"
                      disabled={m !== 'normal' && !perturbedRollout}
                      onClick={() => setMapMode(m)}
                      className={`rounded-md px-2.5 py-1 text-[11px] font-medium capitalize transition ${
                        activeMode === m
                          ? 'bg-cyan-500/20 text-cyan-300'
                          : 'text-slate-400 hover:text-slate-200 disabled:opacity-35'
                      }`}
                    >
                      {m === 'normal' ? 'Prime' : m === 'perturbed' ? 'Multiverse' : 'Difference'}
                    </button>
                  ))}
                </div>
              </div>

              <ForecastPlaybackControls
                dayIdx={dayIdx}
                maxDayIdx={(normalRollout?.length ?? 10) - 1}
                allowD0={Boolean(activeWindow)}
                onChangeDay={onChangeDay}
                isSimulating={loading}
                reducedMotion={reducedMotion}
                compact
              />
            </div>

            <ForecastMap
              title={`India Regional Grid — ${safeFrameDay < 0 ? 'D0 Input' : `Day ${safeFrameDay + 1}`} (${layer.label})`}
              subtitle={`View: ${activeMode === 'normal' ? 'Prime' : activeMode === 'perturbed' ? 'Multiverse' : 'Difference (Multiverse − Prime)'} · Scenario: ${scenarioMeta.label}`}
              grid={activeGrid}
              unit={layer.unit}
              digits={activeMode === 'difference' ? layer.diffDigits : layer.digits}
              palette={activeMode === 'difference' ? 'diverging' : layer.palette}
              diverging={activeMode === 'difference'}
              forcedScale={diffScale ?? sharedScale}
              windVectors={windVectors}
              viewport={viewport}
              onChangeViewport={onChangeViewport}
              scenarioBox={activeMode !== 'normal' ? scenarioMeta.box : undefined}
              regionBox={regionBox}
              selectedCell={selectedCell}
              onSelectCell={(c) => onSelectCell(c)}
              showGeoOverlay={showGeoOverlay}
              showGridLines={showGridLines}
            />

            {selectedCell && activeState3d && (
              <GridCellInspector
                selectedCell={selectedCell}
                selectedRegion={selectedRegion}
                dayIdx={safeFrameDay}
                activeState3d={activeState3d}
                baselineState3d={activeMode === 'perturbed' ? primeState3d : null}
                scenarioLabel={activeMode === 'perturbed' ? scenarioMeta.label : 'Prime'}
                onClearCell={() => onSelectCell(null)}
              />
            )}
          </div>

          {/* Right Column Previews */}
          <div className="space-y-4">
            <div className="rounded-xl border border-slate-800/90 bg-navy-900/80 p-4">
              <div className="mb-2 flex items-center justify-between">
                <h3 className="text-xs font-semibold text-slate-100">
                  10-Day Domain Trend ({layer.shortLabel}, {layer.unit})
                </h3>
                <button
                  type="button"
                  onClick={() => onNavigate('forecast')}
                  className="text-[11px] text-cyan-400 hover:underline"
                >
                  Open Studio →
                </button>
              </div>
              <div className="h-44 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={trendSeries}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="day" stroke="#94a3b8" fontSize={10} />
                    <YAxis stroke="#94a3b8" fontSize={10} domain={['auto', 'auto']} />
                    <Tooltip
                      contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 11 }}
                    />
                    <Line
                      type="monotone"
                      dataKey="normalMean"
                      name={`Prime (${layer.unit})`}
                      stroke="#38bdf8"
                      strokeWidth={2}
                      dot={false}
                    />
                    {perturbedRollout && (
                      <Line
                        type="monotone"
                        dataKey="perturbedMean"
                        name={`Multiverse (${layer.unit})`}
                        stroke="#f59e0b"
                        strokeWidth={2}
                        dot={false}
                      />
                    )}
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Regional Impact Preview */}
            <div className="rounded-xl border border-slate-800/90 bg-navy-900/80 p-4">
              <div className="mb-2 flex items-center justify-between">
                <h3 className="text-xs font-semibold text-slate-100">
                  Regional Rainfall Preview (10-Day Mean)
                </h3>
                <button
                  type="button"
                  onClick={() => onNavigate('impact')}
                  className="text-[11px] text-cyan-400 hover:underline"
                >
                  Impact Explorer →
                </button>
              </div>
              <div className="space-y-1.5 text-xs">
                {indicators.slice(0, 4).map((r) => (
                  <div
                    key={r.region}
                    className="flex items-center justify-between rounded-lg bg-slate-950/70 px-2.5 py-1.5"
                  >
                    <span className="truncate text-slate-300">{r.region}</span>
                    <span className="font-mono text-[11px] text-cyan-300">
                      {r.normalMeanTp.toFixed(2)} mm/d
                      {perturbedRollout && (
                        <span
                          className={`ml-1.5 ${
                            r.deltaTp >= 0 ? 'text-emerald-400' : 'text-rose-400'
                          }`}
                        >
                          ({r.deltaTp >= 0 ? '+' : ''}
                          {r.deltaTp.toFixed(2)})
                        </span>
                      )}
                    </span>
                  </div>
                ))}
              </div>
            </div>

            {/* Recent Saved Runs */}
            <div className="rounded-xl border border-slate-800/90 bg-navy-900/80 p-4">
              <div className="mb-2 flex items-center justify-between">
                <h3 className="text-xs font-semibold text-slate-100">
                  Recently Saved in Neon
                </h3>
                <button
                  type="button"
                  onClick={() => onNavigate('saved')}
                  className="text-[11px] text-cyan-400 hover:underline"
                >
                  View All →
                </button>
              </div>
              {recentRuns.length === 0 ? (
                <p className="text-[11px] text-slate-500">No saved runs yet.</p>
              ) : (
                <div className="space-y-1.5 text-[11px]">
                  {recentRuns.slice(0, 3).map((r) => (
                    <div
                      key={r.id}
                      className="flex items-center justify-between rounded-lg bg-slate-950/70 px-2.5 py-1.5"
                    >
                      <span className="truncate text-slate-200">
                        #{r.id} {r.name}
                      </span>
                      <span className="shrink-0 font-mono text-cyan-300">
                        {r.inference_ms.toFixed(0)} ms
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      ) : (
        <EmptyState
          title="No Forecast Loaded"
          description="Click Run New Simulation above to execute a live 10-day forecast on the FastAPI backend."
        />
      )}
    </div>
  );
};
