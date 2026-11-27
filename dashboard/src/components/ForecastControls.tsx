import React from 'react';
import { Download, Play, RefreshCw, RotateCcw, Save } from 'lucide-react';
import { SCENARIOS } from '../services/api';
import { DISPLAY_LAYERS } from '../utils/climateDisplay';
import { DisplayLayerKey, SampleWindow, ScenarioKey } from '../types/climate';
import { ForecastPlaybackControls } from './ForecastPlaybackControls';

interface ForecastControlsProps {
  windows: SampleWindow[];
  windowIdx: number;
  onChangeWindow: (idx: number) => void;
  layerKey: DisplayLayerKey;
  onChangeLayer: (key: DisplayLayerKey) => void;
  scenario: ScenarioKey;
  onChangeScenario: (sc: ScenarioKey) => void;
  dayIdx: number;
  maxDayIdx?: number;
  allowD0?: boolean;
  onChangeDay: (d: number) => void;
  loading: boolean;
  reducedMotion?: boolean;
  canSave: boolean;
  dbConnected: boolean;
  onRun: () => void;
  onReset: () => void;
  onOpenSave: () => void;
  onOpenExport: () => void;
}

export const ForecastControls: React.FC<ForecastControlsProps> = ({
  windows,
  windowIdx,
  onChangeWindow,
  layerKey,
  onChangeLayer,
  scenario,
  onChangeScenario,
  dayIdx,
  maxDayIdx = 9,
  allowD0 = true,
  onChangeDay,
  loading,
  reducedMotion = false,
  canSave,
  dbConnected,
  onRun,
  onReset,
  onOpenSave,
  onOpenExport,
}) => {
  const activeScenario = SCENARIOS.find((s) => s.key === scenario) ?? SCENARIOS[0];

  return (
    <div className="space-y-4 rounded-xl border border-slate-800/90 bg-navy-900/80 p-4">
      <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
        <div>
          <label
            htmlFor="ctrl-window"
            className="mb-1 block text-[11px] font-medium text-slate-400"
          >
            Initial Validation Window
          </label>
          <select
            id="ctrl-window"
            value={windowIdx}
            disabled={loading}
            onChange={(e) => onChangeWindow(Number(e.target.value))}
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100 disabled:opacity-50"
          >
            {windows.map((w, idx) => (
              <option key={w.id} value={idx}>
                {w.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="ctrl-var" className="mb-1 block text-[11px] font-medium text-slate-400">
            Climate Layer (Display Units)
          </label>
          <select
            id="ctrl-var"
            value={layerKey}
            onChange={(e) => onChangeLayer(e.target.value as DisplayLayerKey)}
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100"
          >
            {DISPLAY_LAYERS.map((l) => (
              <option key={l.key} value={l.key}>
                {l.label} ({l.unit})
              </option>
            ))}
          </select>
        </div>

        <div>
          <label
            htmlFor="ctrl-scenario"
            className="mb-1 block text-[11px] font-medium text-slate-400"
          >
            Perturbation Scenario
          </label>
          <select
            id="ctrl-scenario"
            value={scenario}
            disabled={loading}
            onChange={(e) => onChangeScenario(e.target.value as ScenarioKey)}
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100 disabled:opacity-50"
          >
            {SCENARIOS.map((s) => (
              <option key={s.key} value={s.key}>
                {s.label} ({s.badge})
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-wrap items-end gap-2">
          <button
            type="button"
            onClick={onRun}
            disabled={loading || windows.length === 0}
            className="flex flex-1 items-center justify-center gap-1.5 rounded-lg bg-cyan-500 px-3 py-2 text-xs font-semibold text-slate-950 transition hover:bg-cyan-400 disabled:opacity-50"
          >
            {loading ? (
              <RefreshCw className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
            ) : (
              <Play className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            {loading ? 'Running...' : 'Run Simulation'}
          </button>

          <button
            type="button"
            onClick={onReset}
            disabled={loading}
            title="Reset controls to Normal Day 1"
            aria-label="Reset forecast controls"
            className="rounded-lg border border-slate-700 bg-slate-950 p-2 text-slate-300 hover:bg-slate-800 hover:text-white disabled:opacity-40"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
          </button>

          <button
            type="button"
            onClick={onOpenSave}
            disabled={!canSave || !dbConnected || loading}
            title={
              dbConnected
                ? 'Save simulation summary to Neon PostgreSQL'
                : 'Neon DB offline'
            }
            className="inline-flex items-center gap-1 rounded-lg border border-emerald-500/40 bg-emerald-500/15 px-2.5 py-2 text-xs font-medium text-emerald-300 hover:bg-emerald-500/25 disabled:opacity-40"
          >
            <Save className="h-3.5 w-3.5" aria-hidden="true" />
            Save
          </button>

          <button
            type="button"
            onClick={onOpenExport}
            disabled={!canSave}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-2 text-xs font-medium text-slate-200 hover:bg-slate-800 disabled:opacity-40"
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            Export
          </button>
        </div>
      </div>

      <div className="space-y-2 border-t border-slate-800/80 pt-3">
        <p className="text-[11px] text-slate-400">{activeScenario.description}</p>
        <ForecastPlaybackControls
          dayIdx={dayIdx}
          maxDayIdx={maxDayIdx}
          allowD0={allowD0}
          onChangeDay={onChangeDay}
          isSimulating={loading}
          reducedMotion={reducedMotion}
          compact
        />
      </div>
    </div>
  );
};
