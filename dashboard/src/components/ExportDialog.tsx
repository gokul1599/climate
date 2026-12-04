import React, { useEffect } from 'react';
import { Download, FileJson, FileSpreadsheet, FileText, Image as ImageIcon, X } from 'lucide-react';
import {
  DisplayLayerMeta,
  LocationExportRecord,
  RegionalIndicator,
  ScenarioMeta,
} from '../types/climate';
import {
  exportChartPng,
  exportForecastCsv,
  exportMetadataJson,
  exportQueriedLocationsCsv,
  exportRegionalIndicatorsCsv,
  exportSimulationPdfReport,
} from '../services/exporters';
import {
  generateRollingForecastDates,
  getRollingDayForIndex,
  RollingForecastDay,
} from '../utils/rollingTimeline';

interface ExportDialogProps {
  open: boolean;
  onClose: () => void;
  normalRollout: number[][][][] | null;
  perturbedRollout: number[][][][] | null;
  dayIdx: number;
  rollingDays?: RollingForecastDay[];
  windowLabel: string;
  scenario: ScenarioMeta;
  layer: DisplayLayerMeta;
  modelName: string | null;
  inferenceMs: number | null;
  indicators: RegionalIndicator[];
  queriedLocations?: LocationExportRecord[];
  locationModeLabel?: string;
  chartContainerRef?: React.RefObject<HTMLDivElement>;
}

export const ExportDialog: React.FC<ExportDialogProps> = ({
  open,
  onClose,
  normalRollout,
  perturbedRollout,
  dayIdx,
  rollingDays,
  windowLabel,
  scenario,
  layer,
  modelName,
  inferenceMs,
  indicators,
  queriedLocations = [],
  locationModeLabel = 'Prime Baseline',
  chartContainerRef,
}) => {
  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  const activeRollout = perturbedRollout ?? normalRollout;
  const safeDay = Math.max(0, dayIdx);
  const effectiveDays =
    rollingDays && rollingDays.length >= (activeRollout?.length ?? 10)
      ? rollingDays
      : generateRollingForecastDates(new Date(), activeRollout?.length ?? 10);
  const focusDay = getRollingDayForIndex(effectiveDays, safeDay);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="export-dialog-title"
      onKeyDown={(e) => {
        if (e.key === 'Escape') onClose();
      }}
    >
      <div className="mv-panel w-full max-w-md rounded-xl p-5 shadow-2xl">
        <div className="mb-4 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Download className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
            <h2 id="export-dialog-title" className="font-display text-sm font-semibold text-[#DCE4DF]">
              Export Forecast &amp; Scientific Report
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close export dialog"
            className="rounded-md p-1.5 text-[#AAB6AF] hover:bg-[rgba(220,228,223,0.08)] hover:text-[#DCE4DF]"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <div className="space-y-2.5 text-xs">
          <button
            type="button"
            disabled={!activeRollout}
            onClick={() =>
              activeRollout && exportForecastCsv(activeRollout, safeDay, scenario.key, false, effectiveDays)
            }
            className="flex w-full items-center justify-between rounded-lg border border-[rgba(220,228,223,0.14)] bg-[#080B0A]/80 px-3.5 py-2.5 text-left text-[#DCE4DF] hover:border-[#C7F36B]/45 hover:bg-[rgba(220,228,223,0.06)] disabled:opacity-40"
          >
            <span className="flex items-center gap-2.5">
              <FileSpreadsheet className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
              Export Selected Day CSV (Day {safeDay + 1}
              {focusDay ? ` · ${focusDay.shortDate}` : ''}, °C / mm/d / m/s / hPa)
            </span>
            <span className="text-[11px] text-[#AAB6AF]">.csv</span>
          </button>

          <button
            type="button"
            disabled={!activeRollout}
            onClick={() =>
              activeRollout && exportForecastCsv(activeRollout, safeDay, scenario.key, true, effectiveDays)
            }
            className="flex w-full items-center justify-between rounded-lg border border-[rgba(220,228,223,0.14)] bg-[#080B0A]/80 px-3.5 py-2.5 text-left text-[#DCE4DF] hover:border-[#C7F36B]/45 hover:bg-[rgba(220,228,223,0.06)] disabled:opacity-40"
          >
            <span className="flex items-center gap-2.5">
              <FileSpreadsheet className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
              Export Full 10-Day Rollout CSV (11,520 rows, display units)
            </span>
            <span className="text-[11px] text-[#AAB6AF]">.csv</span>
          </button>

          <button
            type="button"
            disabled={!indicators.length}
            onClick={() => exportRegionalIndicatorsCsv(indicators, scenario.key)}
            className="flex w-full items-center justify-between rounded-lg border border-[rgba(220,228,223,0.14)] bg-[#080B0A]/80 px-3.5 py-2.5 text-left text-[#DCE4DF] hover:border-[#C7F36B]/45 hover:bg-[rgba(220,228,223,0.06)] disabled:opacity-40"
          >
            <span className="flex items-center gap-2.5">
              <FileSpreadsheet className="h-4 w-4 text-amber-300" aria-hidden="true" />
              Export Regional Indicators CSV (6 regions, °C / mm/d / m/s)
            </span>
            <span className="text-[11px] text-[#AAB6AF]">.csv</span>
          </button>

          {queriedLocations.length > 0 && (
            <button
              type="button"
              onClick={() =>
                exportQueriedLocationsCsv(
                  queriedLocations,
                  dayIdx,
                  scenario.key,
                  modelName,
                  locationModeLabel,
                  effectiveDays,
                )
              }
              className="flex w-full items-center justify-between rounded-lg border border-[#C7F36B]/40 bg-[#C7F36B]/12 px-3.5 py-2.5 text-left text-[#DCE4DF] hover:bg-[#C7F36B]/22"
            >
              <span className="flex items-center gap-2.5">
                <FileSpreadsheet className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
                Export Queried Locations CSV ({queriedLocations.length} cities, synchronized values)
              </span>
              <span className="text-[11px] text-[#C7F36B]">.csv</span>
            </button>
          )}

          <button
            type="button"
            onClick={() =>
              exportMetadataJson(
                {
                  exported_at: new Date().toISOString(),
                  simulation_classification: 'MonsoonVerse Simulated Forecast',
                  model: modelName ?? 'Unavailable',
                  display_units: { t2m: 'degC', tp: 'mm/day', wind: 'm/s', msl: 'hPa', tcwv: 'kg/m2' },
                  window: windowLabel,
                  scenario,
                  focus_day: safeDay + 1,
                  focus_day_date: focusDay?.isoDate ?? null,
                  rolling_timeline: effectiveDays.map((d) => ({
                    day: d.dayNumber,
                    date: d.isoDate,
                    label: d.longDate,
                  })),
                  focus_layer: layer.key,
                  inference_ms: inferenceMs,
                  regional_indicators: indicators,
                  queried_locations: queriedLocations,
                },
                `monsoonverse_metadata_${scenario.key}.json`,
              )
            }
            className="flex w-full items-center justify-between rounded-lg border border-[rgba(220,228,223,0.14)] bg-[#080B0A]/80 px-3.5 py-2.5 text-left text-[#DCE4DF] hover:border-[#C7F36B]/45 hover:bg-[rgba(220,228,223,0.06)]"
          >
            <span className="flex items-center gap-2.5">
              <FileJson className="h-4 w-4 text-[#DCE4DF]" aria-hidden="true" />
              Export Simulation Metadata JSON
            </span>
            <span className="text-[11px] text-[#AAB6AF]">.json</span>
          </button>

          <button
            type="button"
            disabled={!chartContainerRef?.current}
            onClick={async () => {
              if (chartContainerRef?.current) {
                await exportChartPng(
                  chartContainerRef.current,
                  `monsoonverse_chart_${scenario.key}_${layer.key}.png`,
                );
              }
            }}
            className="flex w-full items-center justify-between rounded-lg border border-[rgba(220,228,223,0.14)] bg-[#080B0A]/80 px-3.5 py-2.5 text-left text-[#DCE4DF] hover:border-[#C7F36B]/45 hover:bg-[rgba(220,228,223,0.06)] disabled:opacity-40"
          >
            <span className="flex items-center gap-2.5">
              <ImageIcon className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
              Export Forecast Chart Snapshot
            </span>
            <span className="text-[11px] text-[#AAB6AF]">.png</span>
          </button>

          <button
            type="button"
            disabled={!indicators.length}
            onClick={async () => {
              await exportSimulationPdfReport({
                windowLabel,
                scenario,
                layer,
                dayIdx: safeDay,
                rollingDays: effectiveDays,
                modelName,
                inferenceMs,
                indicators,
                hasPerturbation: perturbedRollout !== null,
                queriedLocations,
              });
            }}
            className="flex w-full items-center justify-between rounded-lg border border-[#C7F36B] bg-[#C7F36B] px-3.5 py-2.5 text-left font-semibold text-[#080B0A] hover:bg-[#D9FF89] disabled:opacity-40"
          >
            <span className="flex items-center gap-2.5">
              <FileText className="h-4 w-4 text-[#080B0A]" aria-hidden="true" />
              Generate Simulation PDF Report
            </span>
            <span className="text-[11px] text-[#080B0A]/80">.pdf</span>
          </button>
        </div>
      </div>
    </div>
  );
};
