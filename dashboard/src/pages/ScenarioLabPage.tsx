import React, { useState } from 'react';
import { AlertCircle, CheckCircle2, FileJson, FlaskConical, Play, Save, Upload } from 'lucide-react';
import {
  CustomExperimentPayload,
  CustomPerturbationConfig,
  DisplayLayerKey,
  GridCellSelection,
  LocationMapMarker,
  MapViewportState,
  RegionalIndicator,
  SampleWindow,
  ScenarioKey,
  ScenarioMeta,
  SimulationStatusKind,
} from '../types/climate';
import { buildPerturbation, REGIONS, SCENARIOS, validateExperimentJsonPayload } from '../services/api';
import { getDisplayLayer, getStateFrameForDay } from '../utils/climateDisplay';
import {
  generateRollingForecastDates,
  RollingForecastDay,
} from '../utils/rollingTimeline';
import { ForecastControls } from '../components/ForecastControls';
import { ScenarioComparison } from '../components/ScenarioComparison';
import { RegionalImpactTable } from '../components/RegionalImpactTable';
import { GridCellInspector } from '../components/GridCellInspector';
import { EmptyState } from '../components/EmptyState';
import { LoadingSkeleton } from '../components/LoadingSkeleton';

interface ScenarioLabPageProps {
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
  customPert: CustomPerturbationConfig;
  onChangeCustomPert: (cfg: CustomPerturbationConfig) => void;
  indicators: RegionalIndicator[];
  selectedRegion: string;
  onSelectRegion: (r: string) => void;
  selectedCell: GridCellSelection | null;
  onSelectCell: (c: GridCellSelection | null) => void;
  viewport: MapViewportState;
  onChangeViewport: (v: MapViewportState) => void;
  loading: boolean;
  simStatus: SimulationStatusKind;
  reducedMotion: boolean;
  dbConnected: boolean;
  showGeoOverlay: boolean;
  showGridLines: boolean;
  onRun: () => void;
  onRunCustomJson?: (payload: CustomExperimentPayload, isSyntheticTemplate: boolean) => Promise<void>;
  modelName?: string | null;
  inferenceMs?: number | null;
  simSourceNote?: string;
  onReset: () => void;
  onOpenSave: () => void;
  onOpenExport: () => void;
  chartRef?: React.RefObject<HTMLDivElement>;
  locationMarkers?: LocationMapMarker[];
}

export const ScenarioLabPage: React.FC<ScenarioLabPageProps> = ({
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
  customPert,
  onChangeCustomPert,
  indicators,
  selectedRegion,
  onSelectRegion,
  selectedCell,
  onSelectCell,
  viewport,
  onChangeViewport,
  loading,
  simStatus,
  reducedMotion,
  dbConnected,
  showGeoOverlay,
  showGridLines,
  onRun,
  onRunCustomJson,
  modelName,
  inferenceMs,
  simSourceNote,
  onReset,
  onOpenSave,
  onOpenExport,
  chartRef,
  locationMarkers = [],
}) => {
  const [jsonOpen, setJsonOpen] = useState(false);
  const [jsonText, setJsonText] = useState('');
  const [jsonError, setJsonError] = useState<string | null>(null);
  const [isSyntheticTemplate, setIsSyntheticTemplate] = useState(false);
  const [validatedSummary, setValidatedSummary] = useState<string | null>(null);

  const layer = getDisplayLayer(layerKey);
  const activeRegionBox = REGIONS.find((r) => r.name === selectedRegion)?.box;
  const safeDay = normalRollout ? Math.max(0, Math.min(dayIdx, normalRollout.length - 1)) : 0;

  const primeState = normalRollout ? getStateFrameForDay(normalRollout, safeDay, windows[windowIdx]) : null;
  const pertState = perturbedRollout ? getStateFrameForDay(perturbedRollout, safeDay, windows[windowIdx]) : null;

  const loadTemplateFromActiveWindow = () => {
    const win = windows[windowIdx];
    if (!win) return;
    const pert = buildPerturbation(
      scenario === 'normal' ? 'warm_ocean' : scenario,
      win.init_states[2],
      customPert,
    );
    const tpl: CustomExperimentPayload = {
      init_states: win.init_states,
      doy_sincos: win.doy_sincos,
      steps: 10,
      perturbation: pert,
    };
    setJsonText(JSON.stringify(tpl));
    setIsSyntheticTemplate(true);
    setJsonError(null);
    setValidatedSummary('Loaded Synthetic Demo Template [3 historical states, doy_sincos, 10 steps, perturbation]');
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const txt = await file.text();
    setJsonText(txt);
    setIsSyntheticTemplate(false);
    setJsonError(null);
    setValidatedSummary(`Loaded file "${file.name}" (${(file.size / 1024).toFixed(1)} KB). Click Validate & Run.`);
  };

  const handleValidateAndRunJson = async () => {
    const res = validateExperimentJsonPayload(jsonText);
    if (!res.ok) {
      setJsonError(res.error);
      setValidatedSummary(null);
      return;
    }
    setJsonError(null);
    const p = res.payload;
    setValidatedSummary(
      `Validated R1 JSON: doy=[${p.doy_sincos[0].toFixed(3)}, ${p.doy_sincos[1].toFixed(3)}], steps=${p.steps}, perturbation=${p.perturbation ? 'enabled' : 'null'}`,
    );
    if (onRunCustomJson) {
      await onRunCustomJson(p, isSyntheticTemplate);
    }
  };

  const statusBadgeStyle =
    simStatus === 'running'
      ? 'border-amber-500/40 bg-amber-500/15 text-amber-200'
      : simStatus === 'success'
      ? 'border-[#C7F36B]/45 bg-[#C7F36B]/15 text-[#D9FF89]'
      : simStatus === 'failed'
      ? 'border-rose-500/40 bg-rose-500/15 text-rose-200'
      : 'border-white/15 bg-[#0D1210] text-[#AAB6AF]';

  return (
    <div className="space-y-6">
      <h2 className="sr-only">Scenario Simulation Lab Controls, Comparisons, and Impact Summary</h2>

      {/* Active Provenance & Run Mode Bar */}
      <div className="mv-glass flex flex-wrap items-center justify-between gap-3 rounded-xl px-4 py-2.5 text-xs">
        <div className="flex flex-wrap items-center gap-2 text-[#AAB6AF]">
          <FlaskConical className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
          <span className="font-semibold text-[#DCE4DF]">Active Model:</span>
          <span className="rounded bg-[#C7F36B]/15 px-2 py-0.5 font-mono text-[11px] text-[#C7F36B]">
            {modelName ?? 'Active model unavailable'}
          </span>
          <span className={`rounded-full border px-2 py-0.5 text-[10px] font-medium uppercase ${statusBadgeStyle}`}>
            {simStatus}
          </span>
          {inferenceMs !== null && inferenceMs !== undefined && (
            <span className="font-mono text-[11px] text-[#AAB6AF]">
              {inferenceMs.toFixed(1)} ms
            </span>
          )}
          {simSourceNote && <span className="text-[#AAB6AF]">· {simSourceNote}</span>}
        </div>
        <button
          type="button"
          onClick={() => setJsonOpen((o) => !o)}
          className="inline-flex items-center gap-1.5 rounded-lg border border-white/15 bg-white/5 px-3 py-1.5 text-xs font-medium text-[#C7F36B] hover:border-[#C7F36B]/45 hover:bg-[#C7F36B]/10"
        >
          <FileJson className="h-3.5 w-3.5" aria-hidden="true" />
          {jsonOpen ? 'Hide Custom JSON Experiment' : 'Custom JSON Experiment Input'}
        </button>
      </div>

      {/* Synchronized Playback & Scenario Bar */}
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
        allowD0={false}
        rollingDays={rollingDays}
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

      {jsonOpen && (
        <div className="mv-glass-active space-y-3 rounded-xl p-4 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="flex items-center gap-2 font-display text-sm font-semibold text-[#DCE4DF]">
                Validated Custom R1 Experiment JSON
                {isSyntheticTemplate && (
                  <span className="rounded-full border border-amber-500/40 bg-amber-500/10 px-2 py-0.5 text-[10px] font-medium text-amber-300">
                    Synthetic Demo Template
                  </span>
                )}
              </h3>
              <p className="text-[11px] text-[#AAB6AF]">
                Strict R1 contract: <code>init_states</code>, <code>doy_sincos</code>, integer{' '}
                <code>steps (1..14)</code>, and <code>perturbation</code>. Executes live via{' '}
                <code>POST /simulate</code>.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={loadTemplateFromActiveWindow}
                className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-3 py-1.5 text-xs font-medium text-amber-200 hover:bg-amber-500/20"
              >
                Load Synthetic Demo Template
              </button>
              <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-white/15 bg-white/5 px-3 py-1.5 text-xs font-medium text-[#DCE4DF] hover:border-white/25 hover:bg-white/10">
                <Upload className="h-3.5 w-3.5" aria-hidden="true" />
                Upload .json
                <input type="file" accept=".json,application/json" onChange={handleFileUpload} className="hidden" />
              </label>
              <button
                type="button"
                onClick={handleValidateAndRunJson}
                disabled={loading || !jsonText.trim()}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#C7F36B] px-3.5 py-1.5 text-xs font-semibold text-[#080B0A] shadow-lime-soft hover:bg-[#D9FF89] disabled:opacity-50"
              >
                <Play className="h-3.5 w-3.5" aria-hidden="true" />
                Validate &amp; Run JSON
              </button>
            </div>
          </div>

          <textarea
            aria-label="Custom Experiment JSON Payload"
            rows={5}
            value={jsonText}
            onChange={(e) => {
              setJsonText(e.target.value);
              setIsSyntheticTemplate(false);
            }}
            placeholder='{"init_states": [[[...]]], "doy_sincos": [-0.3, -0.95], "steps": 10, "perturbation": null}'
            className="w-full rounded-lg border border-white/15 bg-[#0D1210] p-3 font-mono text-[11px] text-[#DCE4DF] placeholder:text-[#9EB0A6]"
          />

          {jsonError && (
            <div role="alert" className="flex items-start gap-2 rounded-lg border border-rose-500/40 bg-rose-950/40 px-3 py-2 text-rose-200">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" aria-hidden="true" />
              <span>{jsonError}</span>
            </div>
          )}

          {validatedSummary && !jsonError && (
            <div className="flex items-start gap-2 rounded-lg border border-[#C7F36B]/35 bg-[#C7F36B]/10 px-3 py-2 text-[#D9FF89]">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#C7F36B]" aria-hidden="true" />
              <span>{validatedSummary}</span>
            </div>
          )}
        </div>
      )}

      {/* Three-Part Scenario Workspace (Left: Presets & Summary | Center: Map Comparisons | Right: Comparison Metrics) */}
      {loading && !normalRollout ? (
        <LoadingSkeleton heightClass="h-80" />
      ) : normalRollout ? (
        <>
          <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
            {/* Left Panel: Scenario Presets, Definition Summary, Region Selector */}
            <aside
              aria-label="Scenario presets and configuration summary"
              className="mv-glass space-y-4 rounded-xl p-4 text-xs xl:col-span-3"
            >
              <div>
                <h3 className="font-display text-sm font-semibold text-[#DCE4DF]">1. Scenario Presets</h3>
                <p className="mt-0.5 text-[11px] text-[#AAB6AF]">
                  Choose an official shock contract or build a custom regional perturbation.
                </p>
              </div>

              <div className="space-y-2">
                {SCENARIOS.map((s) => {
                  const active = s.key === scenario;
                  return (
                    <button
                      key={s.key}
                      type="button"
                      disabled={loading}
                      onClick={() => onChangeScenario(s.key)}
                      className={`w-full rounded-lg border p-2.5 text-left transition ${
                        active
                          ? 'border-[#C7F36B]/55 bg-[#C7F36B]/12 text-[#DCE4DF]'
                          : 'border-white/10 bg-[#0D1210]/80 text-[#AAB6AF] hover:border-white/20'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-[#DCE4DF]">{s.label}</span>
                        <span className="rounded border border-white/15 px-1.5 py-0.5 text-[9px] uppercase text-[#AAB6AF]">
                          {s.badge}
                        </span>
                      </div>
                      <p className="mt-1 text-[10px] leading-relaxed text-[#AAB6AF]">
                        {s.description}
                      </p>
                    </button>
                  );
                })}
              </div>

              <div className="rounded-lg border border-white/10 bg-[#0D1210]/85 p-3 space-y-1.5">
                <div className="text-[11px] font-semibold text-amber-300">
                  Pre-Run Perturbation Summary
                </div>
                <div className="text-[11px] text-[#AAB6AF]">
                  Target Window: <span className="text-[#DCE4DF]">{windows[windowIdx]?.label ?? '—'}</span>
                </div>
                <div className="text-[11px] text-[#AAB6AF]">
                  Horizon: <span className="text-[#DCE4DF]">10 Forecast Days</span> (Day {safeDay + 1} viewed)
                </div>
                <div className="text-[11px] text-[#AAB6AF]">
                  Focus Layer: <span className="text-[#C7F36B]">{layer.label} ({layer.unit})</span>
                </div>
                {scenarioMeta.box && (
                  <div className="font-mono text-[10px] text-amber-200/90">
                    Box: {scenarioMeta.box[0]}°–{scenarioMeta.box[1]}°N, {scenarioMeta.box[2]}°–{scenarioMeta.box[3]}°E
                  </div>
                )}
              </div>

              <div className="space-y-1.5">
                <div className="text-[11px] font-medium text-[#AAB6AF]">Region Highlight</div>
                <div className="flex flex-wrap gap-1.5">
                  {REGIONS.map((r) => (
                    <button
                      key={r.name}
                      type="button"
                      onClick={() => onSelectRegion(r.name)}
                      className={`rounded-md border px-2 py-1 text-[10px] transition ${
                        selectedRegion === r.name
                          ? 'border-[#C7F36B]/55 bg-[#C7F36B]/15 text-[#D9FF89]'
                          : 'border-white/10 bg-[#0D1210] text-[#AAB6AF] hover:text-[#DCE4DF]'
                      }`}
                    >
                      {r.name}
                    </button>
                  ))}
                </div>
              </div>
            </aside>

            {/* Center Panel: Synchronized 3-Map Comparison */}
            <div className="xl:col-span-6">
              <ScenarioComparison
                normalRollout={normalRollout}
                perturbedRollout={perturbedRollout}
                dayIdx={dayIdx}
                rollingDays={
                  rollingDays && rollingDays.length >= normalRollout.length
                    ? rollingDays
                    : generateRollingForecastDates(new Date(), normalRollout.length)
                }
                onChangeDay={onChangeDay}
                layer={layer}
                scenario={scenarioMeta}
                customPert={customPert}
                onChangeCustomPert={onChangeCustomPert}
                onRunCustom={onRun}
                loading={loading}
                selectedCell={selectedCell}
                onSelectCell={(c) => onSelectCell(c)}
                locationMarkers={locationMarkers}
                regionBox={activeRegionBox}
                viewport={viewport}
                onChangeViewport={onChangeViewport}
                showGeoOverlay={showGeoOverlay}
                showGridLines={showGridLines}
                chartRef={chartRef}
              />
            </div>

            {/* Right Panel: Comparison Metrics, Regional Delta Digest & Actions */}
            <aside
              aria-label="Scenario comparison metrics"
              className="mv-glass space-y-4 rounded-xl p-4 text-xs xl:col-span-3"
            >
              <div className="flex items-center justify-between gap-2">
                <h3 className="font-display text-sm font-semibold text-[#DCE4DF]">3. Comparison Metrics</h3>
                {dbConnected && (
                  <button
                    type="button"
                    onClick={onOpenSave}
                    disabled={loading}
                    className="inline-flex items-center gap-1 rounded-md border border-[#C7F36B]/45 bg-[#C7F36B]/15 px-2 py-1 text-[10px] font-medium text-[#D9FF89] hover:bg-[#C7F36B]/25 disabled:opacity-40"
                  >
                    <Save className="h-3 w-3" aria-hidden="true" />
                    Save
                  </button>
                )}
              </div>

              <p className="text-[11px] text-[#AAB6AF]">
                10-day regional deltas (Multiverse − Prime) derived from live rollout output.
              </p>

              <div className="space-y-2">
                {indicators.map((ind) => {
                  const isSel = ind.region === selectedRegion;
                  return (
                    <button
                      key={ind.region}
                      type="button"
                      onClick={() => onSelectRegion(ind.region)}
                      className={`w-full rounded-lg border p-2.5 text-left transition ${
                        isSel
                          ? 'border-[#C7F36B]/55 bg-[#C7F36B]/10'
                          : 'border-white/10 bg-[#0D1210]/80 hover:border-white/20'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-medium text-[#DCE4DF]">{ind.region}</span>
                        <span className="font-mono text-[10px] text-[#9EB0A6]">
                          {ind.gridCells} cells
                        </span>
                      </div>
                      <div className="mt-1 grid grid-cols-3 gap-1 font-mono text-[10px]">
                        <span className={ind.deltaTp >= 0 ? 'text-[#C7F36B]' : 'text-rose-300'}>
                          Δtp: {ind.deltaTp >= 0 ? '+' : ''}
                          {ind.deltaTp.toFixed(2)}
                        </span>
                        <span className="text-amber-200">
                          ΔT: {ind.deltaT2m >= 0 ? '+' : ''}
                          {ind.deltaT2m.toFixed(2)}°C
                        </span>
                        <span className="text-[#DCE4DF]">
                          Δ|V|: {ind.deltaWind >= 0 ? '+' : ''}
                          {ind.deltaWind.toFixed(2)}
                        </span>
                      </div>
                    </button>
                  );
                })}
              </div>

              {selectedCell && primeState && (
                <div className="rounded-lg border border-[#C7F36B]/35 bg-[#0D1210]/90 p-3 text-[11px]">
                  <div className="font-semibold text-[#C7F36B]">
                    Cell ({selectedCell.lat.toFixed(1)}°N, {selectedCell.lon.toFixed(1)}°E)
                  </div>
                  <p className="mt-0.5 text-[#AAB6AF]">
                    Inspect full 6-channel values &amp; wind vectors below.
                  </p>
                </div>
              )}
            </aside>
          </div>

          <GridCellInspector
            selectedCell={selectedCell}
            selectedRegion={selectedRegion}
            dayIdx={safeDay}
            rollingDays={
              rollingDays && rollingDays.length >= normalRollout.length
                ? rollingDays
                : generateRollingForecastDates(new Date(), normalRollout.length)
            }
            activeState3d={pertState ?? primeState}
            baselineState3d={pertState ? primeState : null}
            scenarioLabel={pertState ? scenarioMeta.label : 'Prime'}
            locationMarkers={locationMarkers}
            onClearCell={() => onSelectCell(null)}
            onReturnToRegion={() => onSelectCell(null)}
          />

          <RegionalImpactTable
            indicators={indicators}
            hasPerturbation={perturbedRollout !== null}
            selectedRegion={selectedRegion}
            onSelectRegion={onSelectRegion}
          />
        </>
      ) : (
        <EmptyState
          title="Scenario Lab Ready"
          description="Choose Warm Bay of Bengal, Arabian Sea Monsoon Stall, Zero Perturbation Check, Custom Shock, or Custom JSON Experiment Input."
        />
      )}
    </div>
  );
};
