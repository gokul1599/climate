import React, { useRef } from 'react';
import {
  DisplayLayerKey,
  GridCellSelection,
  MapViewportState,
  SampleWindow,
  ScenarioKey,
  ScenarioMeta,
} from '../types/climate';
import { REGIONS } from '../services/api';
import {
  computeSharedScale,
  extractDisplayGrid,
  extractWindVectors,
  getDisplayLayer,
  getStateFrameForDay,
} from '../utils/climateDisplay';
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
}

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
}) => {
  const localChartRef = useRef<HTMLDivElement>(null);
  const activeChartRef = chartRef ?? localChartRef;
  const activeRegionBox = REGIONS.find((r) => r.name === selectedRegion)?.box;
  const layer = getDisplayLayer(layerKey);
  const activeWindow = windows[windowIdx] ?? null;

  const safeDay = normalRollout ? Math.min(dayIdx, normalRollout.length - 1) : 0;
  const primeState = normalRollout ? getStateFrameForDay(normalRollout, safeDay, activeWindow) : null;
  const pertState =
    perturbedRollout && safeDay >= 0
      ? perturbedRollout[safeDay]
      : null;

  const primeGrid = primeState ? extractDisplayGrid(primeState, layer.key) : null;
  const pertGrid = pertState ? extractDisplayGrid(pertState, layer.key) : null;
  const sharedScale = primeGrid && pertGrid ? computeSharedScale(primeGrid, pertGrid) : null;

  const primeWind = layer.key === 'wind' && primeState ? extractWindVectors(primeState, 3) : null;
  const pertWind = layer.key === 'wind' && pertState ? extractWindVectors(pertState, 3) : null;

  return (
    <div className="space-y-6">
      <h2 className="sr-only">Forecast Controls, Spatial Maps, and Cell Inspector</h2>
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
        <span className="text-[11px] font-medium text-slate-400">Region Highlight:</span>
        {REGIONS.map((r) => (
          <button
            key={r.name}
            type="button"
            onClick={() => onSelectRegion(r.name)}
            className={`rounded-lg border px-2.5 py-1 text-[11px] font-medium transition ${
              selectedRegion === r.name
                ? 'border-emerald-400/60 bg-emerald-500/15 text-emerald-200'
                : 'border-slate-800 bg-navy-900/70 text-slate-400 hover:text-slate-200'
            }`}
          >
            {r.name}
          </button>
        ))}
      </div>

      {loading && !normalRollout ? (
        <LoadingSkeleton heightClass="h-96" />
      ) : normalRollout && primeGrid ? (
        <>
          <div className={`grid grid-cols-1 gap-4 ${pertGrid ? 'lg:grid-cols-2' : ''}`}>
            <ForecastMap
              title={`Prime Forecast — ${safeDay < 0 ? 'D0 Input State' : `Day ${safeDay + 1}`} (${layer.label})`}
              subtitle={safeDay < 0 ? 'Latest initialization state (not a prediction)' : layer.description}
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
              showGeoOverlay={showGeoOverlay}
              showGridLines={showGridLines}
            />
            {pertGrid && (
              <ForecastMap
                title={`Multiverse (${scenarioMeta.label}) — Day ${Math.max(0, safeDay) + 1}`}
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
                showGeoOverlay={showGeoOverlay}
                showGridLines={showGridLines}
              />
            )}
          </div>

          <GridCellInspector
            selectedCell={selectedCell}
            selectedRegion={selectedRegion}
            dayIdx={safeDay}
            activeState3d={pertState ?? primeState}
            baselineState3d={pertState ? primeState : null}
            scenarioLabel={pertState ? scenarioMeta.label : 'Prime'}
            onClearCell={() => onSelectCell(null)}
            onReturnToRegion={() => onSelectCell(null)}
          />

          <ForecastCharts
            normalRollout={normalRollout}
            perturbedRollout={perturbedRollout}
            layer={layer}
            selectedRegionName={selectedRegion}
            selectedCell={selectedCell}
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
