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
  LocationMapMarker,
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
import { AnimatedNumber } from '../components/AnimatedNumber';
import { MetricCard } from '../components/MetricCard';
import { EmptyState } from '../components/EmptyState';
import { LoadingSkeleton } from '../components/LoadingSkeleton';
import {
  formatRollingHorizonRange,
  generateRollingForecastDates,
  getRollingDayForIndex,
  RollingForecastDay,
} from '../utils/rollingTimeline';

interface OverviewPageProps {
  normalRollout: number[][][][] | null;
  perturbedRollout: number[][][][] | null;
  activeWindow: SampleWindow | null;
  dayIdx: number;
  rollingDays?: RollingForecastDay[];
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
  locationMarkers?: LocationMapMarker[];
}

export const OverviewPage: React.FC<OverviewPageProps> = ({
  normalRollout,
  perturbedRollout,
  activeWindow,
  dayIdx,
  rollingDays,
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
  locationMarkers = [],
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

  const effectiveDays =
    rollingDays && rollingDays.length >= (normalRollout?.length ?? 10)
      ? rollingDays
      : generateRollingForecastDates(new Date(), normalRollout?.length ?? 10);
  const horizonRange = formatRollingHorizonRange(effectiveDays);
  const activeRollingDay =
    safeFrameDay >= 0 ? getRollingDayForIndex(effectiveDays, safeFrameDay) : null;

  const trendSeries = normalRollout
    ? computeDomainDaySeries(normalRollout, perturbedRollout, layer.key, effectiveDays)
    : [];

  const horizonLabel =
    safeFrameDay < 0
      ? 'D0 Input State (Unperturbed)'
      : activeRollingDay
        ? `Forecast Day ${safeFrameDay + 1} of ${normalRollout?.length ?? 10} · ${activeRollingDay.shortDate}`
        : `Forecast Day ${safeFrameDay + 1} of ${normalRollout?.length ?? 10}`;

  return (
    <div className="space-y-6">
      {/* Hero Banner with Ink Black × Silverglass × Lime Identity */}
      <section className="mv-glass flex flex-wrap items-center justify-between gap-4 rounded-xl p-5 sm:p-6">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-display text-[11px] font-bold uppercase tracking-widest text-[#C7F36B]">
              MONSOONVERSE
            </span>
            <span className="rounded-full border border-[#C7F36B]/35 bg-[#C7F36B]/10 px-2.5 py-0.5 font-mono text-[10px] text-[#C7F36B]">
              Active Model: {modelName ?? 'Unavailable'}
            </span>
          </div>
          <h2 className="font-display text-lg font-bold tracking-tight text-[#DCE4DF] sm:text-2xl">
            One atmosphere. Multiple possible futures.
          </h2>
          <p className="max-w-2xl text-xs text-[#AAB6AF] sm:text-sm">
            An AI-powered digital twin of India&apos;s atmosphere. Explore forecasts and simulate
            alternate weather scenarios generated live on CPU from 3-day ERA5 initial states.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={onRunNew}
            disabled={loading}
            className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg bg-[#C7F36B] px-3.5 py-2 text-xs font-semibold text-[#080B0A] transition hover:bg-[#D9FF89] disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" aria-hidden="true" />
            {loading ? 'Running Simulation...' : 'Run New Simulation'}
          </button>
          <button
            type="button"
            onClick={() => onNavigate('forecast')}
            className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg border border-[rgba(220,228,223,0.16)] bg-[#111815] px-3 py-2 text-xs font-medium text-[#DCE4DF] hover:border-[#C7F36B]/45 hover:bg-[rgba(220,228,223,0.08)]"
          >
            <MapIcon className="h-3.5 w-3.5 text-[#C7F36B]" aria-hidden="true" />
            Explore Forecast
          </button>
          <button
            type="button"
            onClick={() => onNavigate('scenarios')}
            className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg border border-[rgba(220,228,223,0.16)] bg-[#111815] px-3 py-2 text-xs font-medium text-[#DCE4DF] hover:border-[#C7F36B]/45 hover:bg-[rgba(220,228,223,0.08)]"
          >
            <FlaskConical className="h-3.5 w-3.5 text-amber-300" aria-hidden="true" />
            Create Alternate Scenario
          </button>
          <button
            type="button"
            onClick={() => onNavigate('performance')}
            className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg border border-[rgba(220,228,223,0.16)] bg-[#111815] px-3 py-2 text-xs font-medium text-[#DCE4DF] hover:border-[#C7F36B]/45 hover:bg-[rgba(220,228,223,0.08)]"
          >
            <BarChart3 className="h-3.5 w-3.5 text-[#C7F36B]" aria-hidden="true" />
            Scientific Validation
          </button>
        </div>
      </section>

      {/* Priority 1: Interactive Model-Derived Atmospheric Weather Summary Cards */}
      <section aria-label="Live Model-Derived Atmospheric Summary" className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="font-display text-sm font-semibold text-[#DCE4DF]">
              Atmospheric Weather Summary ({horizonLabel})
            </h3>
            <span className="rounded border border-[rgba(220,228,223,0.16)] bg-[#111815] px-2 py-0.5 text-[10px] text-[#C7F36B]">
              {activeMode === 'perturbed' ? `Multiverse (${scenarioMeta.label})` : 'Prime Baseline'}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex rounded-lg border border-[rgba(220,228,223,0.14)] bg-[#080B0A] p-0.5 text-[11px]">
              <button
                type="button"
                onClick={() => {
                  onSelectCell(null);
                  setOverviewScope('india');
                }}
                className={`rounded-md px-2.5 py-1 ${
                  overviewScope === 'india' && !selectedCell
                    ? 'bg-[#C7F36B]/18 text-[#C7F36B]'
                    : 'text-[#AAB6AF] hover:text-[#DCE4DF]'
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
                    ? 'bg-[#C7F36B]/18 text-[#C7F36B]'
                    : 'text-[#AAB6AF] hover:text-[#DCE4DF]'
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
                className="rounded-lg border border-[rgba(220,228,223,0.16)] bg-[#080B0A] px-2.5 py-1 text-[11px] text-[#DCE4DF]"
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
              value={<><AnimatedNumber value={atmosphericSummary.temperatureC} decimals={1} reducedMotion={reducedMotion} /> °C</>}
              sublabel={`${atmosphericSummary.scopeLabel} · Spatial Max ${atmosphericSummary.temperatureMaxC.toFixed(1)} °C`}
              accent="amber"
              active={layerKey === 't2m'}
              onClick={() => onChangeLayer('t2m')}
              icon={<Thermometer className="h-4 w-4" aria-hidden="true" />}
            />
            <MetricCard
              label={`Daily Rainfall · ${horizonLabel}`}
              value={<><AnimatedNumber value={atmosphericSummary.rainfallMmDay} decimals={2} reducedMotion={reducedMotion} /> mm/day</>}
              sublabel={`${interpretRainCategory(atmosphericSummary.rainfallMmDay)} · Peak ${atmosphericSummary.rainfallMaxMmDay.toFixed(1)} mm/d (${atmosphericSummary.heavyRainCells} heavy cells)`}
              accent="lime"
              active={layerKey === 'tp'}
              onClick={() => onChangeLayer('tp')}
              icon={<CloudRain className="h-4 w-4" aria-hidden="true" />}
            />
            <MetricCard
              label={`10m Wind Speed · ${horizonLabel}`}
              value={<><AnimatedNumber value={atmosphericSummary.windSpeedMs} decimals={1} reducedMotion={reducedMotion} /> m/s</>}
              sublabel={`${interpretWindCategory(atmosphericSummary.windSpeedMs)} · Toward ${atmosphericSummary.windCompassToward} (${atmosphericSummary.windDirectionDeg.toFixed(0)}°, max ${atmosphericSummary.windMaxMs.toFixed(1)} m/s)`}
              accent="silver"
              active={layerKey === 'wind'}
              onClick={() => onChangeLayer('wind')}
              icon={<Wind className="h-4 w-4" aria-hidden="true" />}
            />
            <MetricCard
              label={`Atmospheric Moisture · ${horizonLabel}`}
              value={<><AnimatedNumber value={atmosphericSummary.moistureKgM2} decimals={1} reducedMotion={reducedMotion} /> kg/m²</>}
              sublabel={`${atmosphericSummary.scopeLabel} · Mean MSL ${atmosphericSummary.pressureHpa.toFixed(1)} hPa`}
              accent="lime"
              active={layerKey === 'tcwv'}
              onClick={() => onChangeLayer('tcwv')}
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
          accent={backendHealthy ? 'lime' : 'rose'}
          icon={<Activity className="h-3.5 w-3.5" aria-hidden="true" />}
        />
        <MetricCard
          label="CPU Inference"
          value={inferenceMs !== null ? `${inferenceMs.toFixed(1)} ms` : '—'}
          sublabel={`Status: ${simStatus}`}
          accent="lime"
          icon={<Compass className="h-3.5 w-3.5" aria-hidden="true" />}
        />
        <MetricCard
          label="Forecast Horizon"
          value="10 Days"
          sublabel={horizonRange}
          accent="silver"
        />
        <MetricCard
          label="Spatial Grid"
          value="32 × 36"
          sublabel="1°×1° India domain"
          accent="silver"
          icon={<Grid className="h-3.5 w-3.5" aria-hidden="true" />}
        />
        <MetricCard
          label="Variables"
          value="6 + Wind"
          sublabel="°C, mm/d, m/s, hPa, kg/m²"
          accent="silver"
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
            <div className="mv-panel space-y-3 rounded-xl p-3 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <select
                    value={layerKey}
                    onChange={(e) => onChangeLayer(e.target.value as DisplayLayerKey)}
                    aria-label="Overview climate layer"
                    className="rounded-lg border border-[rgba(220,228,223,0.16)] bg-[#080B0A] px-2.5 py-1.5 text-xs text-[#DCE4DF]"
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
                    className="rounded-lg border border-[rgba(220,228,223,0.16)] bg-[#080B0A] px-2.5 py-1.5 text-xs text-[#DCE4DF] disabled:opacity-50"
                  >
                    {SCENARIOS.map((s) => (
                      <option key={s.key} value={s.key}>
                        {s.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="inline-flex rounded-lg border border-[rgba(220,228,223,0.14)] bg-[#080B0A] p-0.5">
                  {(['normal', 'perturbed', 'difference'] as const).map((m) => (
                    <button
                      key={m}
                      type="button"
                      disabled={m !== 'normal' && !perturbedRollout}
                      onClick={() => setMapMode(m)}
                      className={`rounded-md px-2.5 py-1 text-[11px] font-medium capitalize transition ${
                        activeMode === m
                          ? 'bg-[#C7F36B]/20 text-[#C7F36B]'
                          : 'text-[#AAB6AF] hover:text-[#DCE4DF] disabled:opacity-35'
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
                rollingDays={effectiveDays}
                onChangeDay={onChangeDay}
                isSimulating={loading}
                reducedMotion={reducedMotion}
                compact
              />
            </div>

            <ForecastMap
              title={`India Regional Grid — ${
                safeFrameDay < 0
                  ? 'D0 Input'
                  : activeRollingDay
                    ? `Day ${safeFrameDay + 1} (${activeRollingDay.shortDate})`
                    : `Day ${safeFrameDay + 1}`
              } (${layer.label})`}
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
              locationMarkers={locationMarkers}
              showGeoOverlay={showGeoOverlay}
              showGridLines={showGridLines}
            />

            {selectedCell && activeState3d && (
              <GridCellInspector
                selectedCell={selectedCell}
                selectedRegion={selectedRegion}
                dayIdx={safeFrameDay}
                rollingDays={effectiveDays}
                activeState3d={activeState3d}
                baselineState3d={activeMode === 'perturbed' ? primeState3d : null}
                scenarioLabel={activeMode === 'perturbed' ? scenarioMeta.label : 'Prime'}
                locationMarkers={locationMarkers}
                onClearCell={() => onSelectCell(null)}
              />
            )}
          </div>

          {/* Right Column Previews */}
          <div className="space-y-4">
            <div className="mv-glass rounded-xl p-4">
              <div className="mb-2 flex items-center justify-between">
                <h3 className="font-display text-xs font-semibold text-[#DCE4DF]">
                  {horizonRange} Domain Trend ({layer.shortLabel}, {layer.unit})
                </h3>
                <button
                  type="button"
                  onClick={() => onNavigate('forecast')}
                  className="text-[11px] text-[#C7F36B] hover:underline"
                >
                  Open Studio →
                </button>
              </div>
              <div className="h-44 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={trendSeries}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(220,228,223,0.12)" />
                    <XAxis dataKey="label" stroke="#AAB6AF" fontSize={10} />
                    <YAxis stroke="#AAB6AF" fontSize={10} domain={['auto', 'auto']} />
                    <Tooltip
                      contentStyle={{ backgroundColor: '#111815', borderColor: 'rgba(220,228,223,0.2)', color: '#DCE4DF', fontSize: 11 }}
                    />
                    <Line
                      type="monotone"
                      dataKey="normalMean"
                      name={`Prime (${layer.unit})`}
                      stroke="#C7F36B"
                      strokeWidth={2}
                      dot={false}
                    />
                    {perturbedRollout && (
                      <Line
                        type="monotone"
                        dataKey="perturbedMean"
                        name={`Multiverse (${layer.unit})`}
                        stroke="#F27D42"
                        strokeWidth={2}
                        dot={false}
                      />
                    )}
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Regional Impact Preview */}
            <div className="mv-glass rounded-xl p-4">
              <div className="mb-2 flex items-center justify-between">
                <h3 className="font-display text-xs font-semibold text-[#DCE4DF]">
                  Regional Rainfall Preview (10-Day Mean)
                </h3>
                <button
                  type="button"
                  onClick={() => onNavigate('impact')}
                  className="text-[11px] text-[#C7F36B] hover:underline"
                >
                  Impact Explorer →
                </button>
              </div>
              <div className="space-y-1.5 text-xs">
                {indicators.slice(0, 4).map((r) => (
                  <div
                    key={r.region}
                    className="flex items-center justify-between rounded-lg border border-[rgba(220,228,223,0.08)] bg-[#080B0A]/70 px-2.5 py-1.5"
                  >
                    <span className="truncate text-[#DCE4DF]">{r.region}</span>
                    <span className="font-mono text-[11px] tabular-nums text-[#C7F36B]">
                      {r.normalMeanTp.toFixed(2)} mm/d
                      {perturbedRollout && (
                        <span
                          className={`ml-1.5 ${
                            r.deltaTp >= 0 ? 'text-[#D9FF89]' : 'text-rose-300'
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
            <div className="mv-glass rounded-xl p-4">
              <div className="mb-2 flex items-center justify-between">
                <h3 className="font-display text-xs font-semibold text-[#DCE4DF]">
                  Recently Saved in Neon
                </h3>
                <button
                  type="button"
                  onClick={() => onNavigate('saved')}
                  className="text-[11px] text-[#C7F36B] hover:underline"
                >
                  View All →
                </button>
              </div>
              {recentRuns.length === 0 ? (
                <p className="text-[11px] text-[#AAB6AF]">No saved runs yet.</p>
              ) : (
                <div className="space-y-1.5 text-[11px]">
                  {recentRuns.slice(0, 3).map((r) => (
                    <div
                      key={r.id}
                      className="flex items-center justify-between rounded-lg border border-[rgba(220,228,223,0.08)] bg-[#080B0A]/70 px-2.5 py-1.5"
                    >
                      <span className="truncate text-[#DCE4DF]">
                        #{r.id} {r.name}
                      </span>
                      <span className="shrink-0 font-mono tabular-nums text-[#C7F36B]">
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
