import React, { useMemo, useRef, useState } from 'react';
import { Layers, SplitSquareHorizontal } from 'lucide-react';
import {
  DisplayLayerKey,
  GridCellSelection,
  LocationMapMarker,
  MapViewportState,
  SampleWindow,
  ScenarioKey,
  ScenarioMeta,
} from '../types/climate';
import { REGIONS } from '../services/api';
import {
  computeDifferenceGrid,
  computeSharedScale,
  computeSymmetricDivergingScale,
  extractDisplayGrid,
  extractWindVectors,
  getDisplayLayer,
  getStateFrameForDay,
} from '../utils/climateDisplay';
import { ParsedLocationQuery } from '../utils/locationParser';
import {
  generateRollingForecastDates,
  getRollingDayForIndex,
  RollingForecastDay,
} from '../utils/rollingTimeline';
import { ConversationalWeatherExplorer } from '../components/ConversationalWeatherExplorer';
import { ForecastControls } from '../components/ForecastControls';
import { ForecastMap } from '../components/ForecastMap';
import { ForecastCharts } from '../components/ForecastCharts';
import { GridCellInspector } from '../components/GridCellInspector';
import { EmptyState } from '../components/EmptyState';
import { LoadingSkeleton } from '../components/LoadingSkeleton';

interface ForecastStudioPageProps {
  windows: SampleWindow[];
  windowIdx: number;
  onChangeWindow: (idx: number) => void;
  layerKey: DisplayLayerKey;
  onChangeLayer: (k: DisplayLayerKey) => void;
  scenario: ScenarioKey;
  scenarioMeta: ScenarioMeta;
  onChangeScenario: (s: ScenarioKey) => void;
  dayIdx: number;
  rollingDays?: RollingForecastDay[];
  onChangeDay: (d: number) => void;
  normalRollout: number[][][][] | null;
  perturbedRollout: number[][][][] | null;
  loading: boolean;
  reducedMotion: boolean;
  dbConnected: boolean;
  selectedRegion: string;
  onSelectRegion: (r: string) => void;
  selectedCell: GridCellSelection | null;
  onSelectCell: (c: GridCellSelection | null) => void;
  viewport: MapViewportState;
  onChangeViewport: (v: MapViewportState) => void;
  showGeoOverlay: boolean;
  showGridLines: boolean;
  onRun: () => void;
  onReset: () => void;
  onOpenSave: () => void;
  onOpenExport: () => void;
  chartRef: React.RefObject<HTMLDivElement>;
  modelName?: string | null;
  lastSimAt?: string | null;
  simError?: string | null;
  locationQuery?: string;
  onChangeLocationQuery?: (q: string) => void;
  parsedLocationQuery?: ParsedLocationQuery | null;
  onSubmitLocationQuery?: (q: string) => void;
  onClearLocationQuery?: () => void;
  locationMarkers?: LocationMapMarker[];
}

type StudioViewMode = 'compare' | 'prime' | 'multiverse' | 'difference';

const STUDIO_LAYER_PILLS: { key: DisplayLayerKey; label: string; unit: string }[] = [
  { key: 't2m', label: 'Temperature', unit: '°C' },
  { key: 'tp', label: 'Rainfall', unit: 'mm/day' },
  { key: 'wind', label: 'Wind', unit: 'm/s' },
  { key: 'msl', label: 'Pressure', unit: 'hPa' },
  { key: 'tcwv', label: 'Moisture', unit: 'kg/m²' },
];

export const ForecastStudioPage: React.FC<ForecastStudioPageProps> = ({
  windows,
  windowIdx,
  onChangeWindow,
  layerKey,
  onChangeLayer,
  scenario,
  scenarioMeta,
  onChangeScenario,
  dayIdx,
  rollingDays,
  onChangeDay,
  normalRollout,
  perturbedRollout,
  loading,
  reducedMotion,
  dbConnected,
  selectedRegion,
  onSelectRegion,
  selectedCell,
  onSelectCell,
  viewport,
  onChangeViewport,
  showGeoOverlay,
  showGridLines,
  onRun,
  onReset,
  onOpenSave,
  onOpenExport,
  chartRef,
  modelName = null,
  lastSimAt = null,
  simError = null,
  locationQuery = '',
  onChangeLocationQuery,
  parsedLocationQuery = null,
  onSubmitLocationQuery,
  onClearLocationQuery,
  locationMarkers = [],
}) => {
  const localChartRef = useRef<HTMLDivElement>(null);
  const activeChartRef = chartRef ?? localChartRef;
  const [studioMode, setStudioMode] = useState<StudioViewMode>('compare');

  const activeRegionBox = REGIONS.find((r) => r.name === selectedRegion)?.box;
  const layer = getDisplayLayer(layerKey);
  const activeWindow = windows[windowIdx] ?? null;

  const safeDay = normalRollout ? Math.min(dayIdx, normalRollout.length - 1) : 0;
  const primeState = normalRollout ? getStateFrameForDay(normalRollout, safeDay, activeWindow) : null;
  const pertState = perturbedRollout && safeDay >= 0 ? perturbedRollout[safeDay] : null;
  const effectiveMode: StudioViewMode = pertState ? studioMode : 'prime';

  const primeGrid = useMemo(
    () => (primeState ? extractDisplayGrid(primeState, layer.key) : null),
    [primeState, layer.key],
  );
  const pertGrid = useMemo(
    () => (pertState ? extractDisplayGrid(pertState, layer.key) : null),
    [pertState, layer.key],
  );
  const diffGrid = useMemo(
    () => (primeGrid && pertGrid ? computeDifferenceGrid(pertGrid, primeGrid) : null),
    [primeGrid, pertGrid],
  );
  const sharedScale = useMemo(
    () => (primeGrid && pertGrid ? computeSharedScale(primeGrid, pertGrid) : null),
    [primeGrid, pertGrid],
  );
  const diffScale = useMemo(
    () => (diffGrid ? computeSymmetricDivergingScale(diffGrid) : null),
    [diffGrid],
  );

  const primeWind = useMemo(
    () => (layer.key === 'wind' && primeState ? extractWindVectors(primeState, 3) : null),
    [layer.key, primeState],
  );
  const pertWind = useMemo(
    () => (layer.key === 'wind' && pertState ? extractWindVectors(pertState, 3) : null),
    [layer.key, pertState],
  );

  const activeInspectedState =
    effectiveMode === 'multiverse' && pertState ? pertState : pertState ?? primeState;
  const activeBaselineState =
    pertState && effectiveMode !== 'prime' ? primeState : null;

  const domainStats = useMemo(() => {
    const g =
      effectiveMode === 'difference' && diffGrid
        ? diffGrid
        : effectiveMode === 'multiverse' && pertGrid
          ? pertGrid
          : primeGrid;
    if (!g) return null;
    let mn = Infinity;
    let mx = -Infinity;
    let sum = 0;
    for (let i = 0; i < 32; i++) {
      for (let j = 0; j < 36; j++) {
        const v = g[i][j];
        if (v < mn) mn = v;
        if (v > mx) mx = v;
        sum += v;
      }
    }
    return { min: mn, mean: sum / (32 * 36), max: mx };
  }, [effectiveMode, diffGrid, pertGrid, primeGrid]);

  const showSideBySide = Boolean(pertGrid && effectiveMode === 'compare');
  const effectiveDays =
    rollingDays && rollingDays.length >= (normalRollout?.length ?? 10)
      ? rollingDays
      : generateRollingForecastDates(new Date(), normalRollout?.length ?? 10);
  const activeRollingDay = safeDay >= 0 ? getRollingDayForIndex(effectiveDays, safeDay) : null;
  const dayLabel =
    safeDay < 0
      ? 'D0 Input State'
      : activeRollingDay
        ? `Day ${safeDay + 1} (${activeRollingDay.shortDate})`
        : `Day ${safeDay + 1}`;

  return (
    <div className="space-y-6">
      <h2 className="sr-only">Forecast Controls, 2D Spatial Maps, and Cell Inspector</h2>

      <ForecastControls
        windows={windows}
        windowIdx={windowIdx}
        onChangeWindow={onChangeWindow}
        layerKey={layerKey}
        onChangeLayer={onChangeLayer}
        scenario={scenario}
        onChangeScenario={onChangeScenario}
        dayIdx={dayIdx}
        maxDayIdx={(normalRollout?.length ?? 10) - 1}
        allowD0={Boolean(activeWindow)}
        rollingDays={effectiveDays}
        onChangeDay={onChangeDay}
        loading={loading}
        reducedMotion={reducedMotion}
        canSave={Boolean(normalRollout)}
        dbConnected={dbConnected}
        onRun={onRun}
        onReset={onReset}
        onOpenSave={onOpenSave}
        onOpenExport={onOpenExport}
      />

      {/* Region Quick Filter */}
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <span className="text-[11px] font-medium text-[#AAB6AF]">Region Highlight:</span>
        {REGIONS.map((r) => (
          <button
            key={r.name}
            type="button"
            onClick={() => onSelectRegion(r.name)}
            className={`min-h-[30px] rounded-lg border px-2.5 py-1 text-[11px] font-medium transition ${
              selectedRegion === r.name
                ? 'border-[#C7F36B]/55 bg-[#C7F36B]/14 text-[#C7F36B]'
                : 'border-[rgba(220,228,223,0.14)] bg-[#111815] text-[#AAB6AF] hover:border-[rgba(220,228,223,0.26)] hover:text-[#DCE4DF]'
            }`}
          >
            {r.name}
          </button>
        ))}
      </div>

      {loading && !normalRollout ? (
        <LoadingSkeleton heightClass="h-96" />
      ) : normalRollout && primeState && primeGrid ? (
        <>
          {/* Refined 2D Layer Selector, Mode Toolbar & Live Spatial Stats */}
          <div
            role="toolbar"
            aria-label="2D climate layer and comparison mode controls"
            className="mv-glass flex flex-wrap items-center justify-between gap-3 rounded-xl px-4 py-3 text-xs"
          >
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="mr-1 inline-flex items-center gap-1.5 text-[11px] font-medium text-[#AAB6AF]">
                <Layers className="h-3.5 w-3.5 text-[#C7F36B]" aria-hidden="true" />
                Layer:
              </span>
              {STUDIO_LAYER_PILLS.map((pill) => {
                const active = layerKey === pill.key && effectiveMode !== 'difference';
                return (
                  <button
                    key={pill.key}
                    type="button"
                    aria-pressed={layerKey === pill.key}
                    onClick={() => {
                      onChangeLayer(pill.key);
                      if (effectiveMode === 'difference') setStudioMode('compare');
                    }}
                    className={`min-h-[30px] rounded-lg border px-2.5 py-1 text-[11px] font-medium transition ${
                      active
                        ? 'border-[#C7F36B]/55 bg-[#C7F36B]/14 text-[#C7F36B]'
                        : 'border-[rgba(220,228,223,0.14)] bg-[#080B0A] text-[#AAB6AF] hover:border-[rgba(220,228,223,0.26)] hover:text-[#DCE4DF]'
                    }`}
                  >
                    {pill.label}{' '}
                    <span className="font-mono text-[10px] opacity-80">({pill.unit})</span>
                  </button>
                );
              })}

              <button
                type="button"
                disabled={!pertGrid}
                aria-pressed={effectiveMode === 'difference'}
                title={
                  pertGrid
                    ? 'Show symmetric diverging Prime vs Multiverse difference map'
                    : 'Run a perturbation scenario (e.g., Warm Bay of Bengal) to enable Difference view'
                }
                onClick={() =>
                  setStudioMode((m) => (m === 'difference' ? 'compare' : 'difference'))
                }
                className={`min-h-[30px] rounded-lg border px-2.5 py-1 text-[11px] font-medium transition ${
                  effectiveMode === 'difference'
                    ? 'border-[#F27D42]/65 bg-[#F27D42]/16 text-[#FDBA74]'
                    : 'border-[rgba(220,228,223,0.14)] bg-[#080B0A] text-[#AAB6AF] hover:border-[rgba(220,228,223,0.26)] hover:text-[#DCE4DF] disabled:opacity-40'
                }`}
              >
                Prime vs Multiverse Δ
              </button>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {pertGrid && (
                <div className="inline-flex items-center rounded-lg border border-[rgba(220,228,223,0.14)] bg-[#080B0A] p-0.5">
                  {(
                    [
                      ['compare', 'Side-by-Side'],
                      ['prime', 'Prime'],
                      ['multiverse', 'Multiverse'],
                      ['difference', 'Difference'],
                    ] as const
                  ).map(([modeId, label]) => (
                    <button
                      key={modeId}
                      type="button"
                      onClick={() => setStudioMode(modeId)}
                      className={`inline-flex min-h-[26px] items-center gap-1 rounded-md px-2 py-0.5 text-[11px] font-medium transition ${
                        effectiveMode === modeId
                          ? 'bg-[#C7F36B]/18 text-[#C7F36B]'
                          : 'text-[#AAB6AF] hover:text-[#DCE4DF]'
                      }`}
                    >
                      {modeId === 'compare' && (
                        <SplitSquareHorizontal className="h-3 w-3" aria-hidden="true" />
                      )}
                      {label}
                    </button>
                  ))}
                </div>
              )}

              {domainStats && (
                <div className="rounded-lg border border-[rgba(220,228,223,0.14)] bg-[#080B0A] px-2.5 py-1 font-mono text-[10px] tabular-nums text-[#AAB6AF]">
                  Min{' '}
                  <span className="text-[#DCE4DF]">
                    {domainStats.min.toFixed(effectiveMode === 'difference' ? layer.diffDigits : layer.digits)}
                  </span>{' '}
                  · Mean{' '}
                  <span className="text-[#C7F36B]">
                    {domainStats.mean.toFixed(effectiveMode === 'difference' ? layer.diffDigits : layer.digits)}
                  </span>{' '}
                  · Max{' '}
                  <span className="text-[#DCE4DF]">
                    {domainStats.max.toFixed(effectiveMode === 'difference' ? layer.diffDigits : layer.digits)}{' '}
                    {layer.unit}
                  </span>
                </div>
              )}
            </div>
          </div>

          {/* Prominent Central 2D Spatial Visualization + Synchronized Inspector */}
          {showSideBySide && pertGrid ? (
            <div className="space-y-4">
              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                <ForecastMap
                  title={`Prime Forecast — ${dayLabel} (${layer.label})`}
                  subtitle={
                    safeDay < 0 ? 'Latest initialization state (not a prediction)' : layer.description
                  }
                  grid={primeGrid}
                  unit={layer.unit}
                  digits={layer.digits}
                  palette={layer.palette}
                  forcedScale={sharedScale}
                  windVectors={primeWind}
                  viewport={viewport}
                  onChangeViewport={onChangeViewport}
                  regionBox={activeRegionBox}
                  selectedCell={selectedCell}
                  onSelectCell={(c) => onSelectCell(c)}
                  locationMarkers={locationMarkers}
                  showGeoOverlay={showGeoOverlay}
                  showGridLines={showGridLines}
                  dayLabel={dayLabel}
                  modelName={modelName ?? undefined}
                />
                <ForecastMap
                  title={`Multiverse (${scenarioMeta.label}) — ${dayLabel}`}
                  subtitle="Perturbed rollout on identical color scale & synced viewport"
                  grid={pertGrid}
                  unit={layer.unit}
                  digits={layer.digits}
                  palette={layer.palette}
                  forcedScale={sharedScale}
                  windVectors={pertWind}
                  viewport={viewport}
                  onChangeViewport={onChangeViewport}
                  scenarioBox={scenarioMeta.box}
                  regionBox={activeRegionBox}
                  selectedCell={selectedCell}
                  onSelectCell={(c) => onSelectCell(c)}
                  locationMarkers={locationMarkers}
                  showGeoOverlay={showGeoOverlay}
                  showGridLines={showGridLines}
                  dayLabel={dayLabel}
                  modelName={modelName ?? undefined}
                />
              </div>

              <GridCellInspector
                selectedCell={selectedCell}
                selectedRegion={selectedRegion}
                dayIdx={safeDay}
                rollingDays={effectiveDays}
                activeState3d={activeInspectedState}
                baselineState3d={activeBaselineState}
                scenarioLabel={pertState ? scenarioMeta.label : 'Prime'}
                locationMarkers={locationMarkers}
                onClearCell={() => onSelectCell(null)}
                onReturnToRegion={() => onSelectCell(null)}
              />
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
              <div className="xl:col-span-8">
                {effectiveMode === 'difference' && diffGrid && diffScale ? (
                  <ForecastMap
                    title={`Difference (Multiverse − Prime) — ${dayLabel} (${layer.label})`}
                    subtitle={`Symmetric zero-centered delta (${scenarioMeta.label})`}
                    grid={diffGrid}
                    unit={layer.unit}
                    digits={layer.diffDigits}
                    palette="diverging"
                    diverging
                    forcedScale={{ min: diffScale.min, max: diffScale.max }}
                    viewport={viewport}
                    onChangeViewport={onChangeViewport}
                    scenarioBox={scenarioMeta.box}
                    regionBox={activeRegionBox}
                    selectedCell={selectedCell}
                    onSelectCell={(c) => onSelectCell(c)}
                    locationMarkers={locationMarkers}
                    showGeoOverlay={showGeoOverlay}
                    showGridLines={showGridLines}
                    dayLabel={dayLabel}
                    modelName={modelName ?? undefined}
                  />
                ) : (
                  <ForecastMap
                    title={`${
                      effectiveMode === 'multiverse' && pertGrid
                        ? `Multiverse (${scenarioMeta.label})`
                        : 'Prime Forecast'
                    } — ${dayLabel} (${layer.label})`}
                    subtitle={
                      safeDay < 0
                        ? 'Latest initialization state (not a prediction)'
                        : layer.description
                    }
                    grid={effectiveMode === 'multiverse' && pertGrid ? pertGrid : primeGrid}
                    unit={layer.unit}
                    digits={layer.digits}
                    palette={layer.palette}
                    forcedScale={sharedScale}
                    windVectors={
                      effectiveMode === 'multiverse' && pertWind ? pertWind : primeWind
                    }
                    viewport={viewport}
                    onChangeViewport={onChangeViewport}
                    scenarioBox={
                      effectiveMode === 'multiverse' && pertGrid ? scenarioMeta.box : undefined
                    }
                    regionBox={activeRegionBox}
                    selectedCell={selectedCell}
                    onSelectCell={(c) => onSelectCell(c)}
                    locationMarkers={locationMarkers}
                    showGeoOverlay={showGeoOverlay}
                    showGridLines={showGridLines}
                    dayLabel={dayLabel}
                    modelName={modelName ?? undefined}
                  />
                )}
              </div>

              <div className="space-y-4 xl:col-span-4">
                <GridCellInspector
                  selectedCell={selectedCell}
                  selectedRegion={selectedRegion}
                  dayIdx={safeDay}
                  rollingDays={effectiveDays}
                  activeState3d={activeInspectedState}
                  baselineState3d={activeBaselineState}
                  scenarioLabel={pertState ? scenarioMeta.label : 'Prime'}
                  locationMarkers={locationMarkers}
                  onClearCell={() => onSelectCell(null)}
                  onReturnToRegion={() => onSelectCell(null)}
                />

                {diffGrid && diffScale && effectiveMode !== 'difference' && (
                  <ForecastMap
                    title={`Scenario Anomaly (Δ) — ${dayLabel}`}
                    subtitle="Symmetric zero-centered Multiverse − Prime delta"
                    grid={diffGrid}
                    unit={layer.unit}
                    digits={layer.diffDigits}
                    palette="diverging"
                    diverging
                    forcedScale={{ min: diffScale.min, max: diffScale.max }}
                    viewport={viewport}
                    onChangeViewport={onChangeViewport}
                    scenarioBox={scenarioMeta.box}
                    regionBox={activeRegionBox}
                    selectedCell={selectedCell}
                    onSelectCell={(c) => onSelectCell(c)}
                    locationMarkers={locationMarkers}
                    showGeoOverlay={showGeoOverlay}
                    showGridLines={showGridLines}
                    compact
                  />
                )}
              </div>
            </div>
          )}

          <ConversationalWeatherExplorer
            query={locationQuery}
            onChangeQuery={(q) => onChangeLocationQuery?.(q)}
            parsedQuery={parsedLocationQuery}
            onSubmitQuery={(q) => onSubmitLocationQuery?.(q)}
            onClearQuery={() => onClearLocationQuery?.()}
            dayIdx={safeDay}
            rollingDays={effectiveDays}
            activeState3d={activeInspectedState}
            baselineState3d={activeBaselineState}
            modeLabel={pertState ? `Multiverse (${scenarioMeta.label})` : 'Prime Baseline'}
            isMultiverse={Boolean(pertState)}
            modelName={modelName}
            lastSimAt={lastSimAt}
            loading={loading}
            simError={simError}
            selectedCell={selectedCell}
            onSelectCell={(c) => onSelectCell(c)}
            reducedMotion={reducedMotion}
          />

          <ForecastCharts
            normalRollout={normalRollout}
            perturbedRollout={perturbedRollout}
            layer={layer}
            selectedRegionName={selectedRegion}
            selectedCell={selectedCell}
            rollingDays={effectiveDays}
            onClearCell={() => onSelectCell(null)}
            chartRef={activeChartRef}
          />
        </>
      ) : (
        <EmptyState
          title="Ready to Simulate"
          description="Select an initial validation window, climate layer, and scenario, then click Run Simulation."
        />
      )}
    </div>
  );
};
