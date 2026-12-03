import React from 'react';
import { Download, Play, RefreshCw, RotateCcw, Save } from 'lucide-react';
import { SCENARIOS } from '../services/api';
import { DISPLAY_LAYERS } from '../utils/climateDisplay';
import { DisplayLayerKey, SampleWindow, ScenarioKey } from '../types/climate';
import {
  formatRollingHorizonRange,
  generateRollingForecastDates,
  RollingForecastDay,
} from '../utils/rollingTimeline';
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
  rollingDays?: RollingForecastDay[];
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
  rollingDays,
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
    <div className="mv-glass space-y-4 rounded-xl p-4">
      <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
        <div>
          <label
            htmlFor="ctrl-window"
            className="mb-1 block text-[11px] font-medium text-[#AAB6AF]"
          >
            Initial Validation Window
          </label>
          <select
            id="ctrl-window"
            value={windowIdx}
            disabled={loading}
            onChange={(e) => onChangeWindow(Number(e.target.value))}
            className="w-full rounded-lg border border-[rgba(220,228,223,0.16)] bg-[#080B0A] px-3 py-2 text-xs text-[#DCE4DF] disabled:opacity-50"
          >
            {windows.map((w, idx) => (
              <option key={w.id} value={idx}>
                {w.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="ctrl-var" className="mb-1 block text-[11px] font-medium text-[#AAB6AF]">
            Climate Layer (Display Units)
          </label>
          <select
            id="ctrl-var"
            value={layerKey}
            onChange={(e) => onChangeLayer(e.target.value as DisplayLayerKey)}
            className="w-full rounded-lg border border-[rgba(220,228,223,0.16)] bg-[#080B0A] px-3 py-2 text-xs text-[#DCE4DF]"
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
            className="mb-1 block text-[11px] font-medium text-[#AAB6AF]"
          >
            Perturbation Scenario
          </label>
          <select
            id="ctrl-scenario"
            value={scenario}
            disabled={loading}
            onChange={(e) => onChangeScenario(e.target.value as ScenarioKey)}
            className="w-full rounded-lg border border-[rgba(220,228,223,0.16)] bg-[#080B0A] px-3 py-2 text-xs text-[#DCE4DF] disabled:opacity-50"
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
            className="flex flex-1 items-center justify-center gap-1.5 rounded-lg bg-[#C7F36B] px-3 py-2 text-xs font-semibold text-[#080B0A] transition hover:bg-[#D9FF89] disabled:opacity-50"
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
            className="rounded-lg border border-[rgba(220,228,223,0.16)] bg-[#111815] p-2 text-[#DCE4DF] hover:border-[#C7F36B]/45 hover:bg-[rgba(220,228,223,0.08)] disabled:opacity-40"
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
            className="inline-flex items-center gap-1 rounded-lg border border-[#C7F36B]/40 bg-[#C7F36B]/12 px-2.5 py-2 text-xs font-medium text-[#C7F36B] hover:bg-[#C7F36B]/22 disabled:opacity-40"
          >
            <Save className="h-3.5 w-3.5" aria-hidden="true" />
            Save
          </button>

          <button
            type="button"
            onClick={onOpenExport}
            disabled={!canSave}
            className="inline-flex items-center gap-1 rounded-lg border border-[rgba(220,228,223,0.16)] bg-[#111815] px-2.5 py-2 text-xs font-medium text-[#DCE4DF] hover:border-[#C7F36B]/45 hover:bg-[rgba(220,228,223,0.08)] disabled:opacity-40"
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            Export
          </button>
        </div>
      </div>

      <div className="space-y-2 border-t border-[rgba(220,228,223,0.1)] pt-3">
        <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
          <p className="text-[#AAB6AF]">{activeScenario.description}</p>
          <span className="font-mono text-[10px] text-[#DCE4DF]">
            <span className="text-[#C7F36B]">MonsoonVerse Simulated Forecast</span> · Rolling Window:{' '}
            {formatRollingHorizonRange(
              rollingDays && rollingDays.length >= maxDayIdx + 1
                ? rollingDays
                : generateRollingForecastDates(new Date(), maxDayIdx + 1),
            )}{' '}
            · Init Sample: {windows[windowIdx]?.label ?? 'ERA5 2005–2021'}
          </span>
        </div>
        <p className="text-[10px] text-[#9EB0A6]">
          Calendar dates anchor Forecast Days 1–{maxDayIdx + 1} to your local today; atmospheric
          states roll forward from historical 2005–2021 ERA5 sample initializations (not live
          station observations).
        </p>
        <ForecastPlaybackControls
          dayIdx={dayIdx}
          maxDayIdx={maxDayIdx}
          allowD0={allowD0}
          rollingDays={rollingDays}
          onChangeDay={onChangeDay}
          isSimulating={loading}
          reducedMotion={reducedMotion}
          compact
        />
      </div>
    </div>
  );
};
