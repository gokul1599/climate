import React from 'react';
import { Compass, MapPin, RotateCcw, X } from 'lucide-react';
import { GridCellSelection } from '../types/climate';
import { extractCellWeatherDetails, WIND_DIRECTION_CONVENTION } from '../utils/climateDisplay';

interface GridCellInspectorProps {
  selectedCell: GridCellSelection | null;
  selectedRegion: string;
  dayIdx: number;
  activeState3d: number[][][] | null;
  baselineState3d?: number[][][] | null;
  scenarioLabel: string;
  onClearCell: () => void;
  onReturnToRegion?: () => void;
}

export const GridCellInspector: React.FC<GridCellInspectorProps> = ({
  selectedCell,
  selectedRegion,
  dayIdx,
  activeState3d,
  baselineState3d,
  scenarioLabel,
  onClearCell,
  onReturnToRegion,
}) => {
  if (!selectedCell || !activeState3d) {
    return (
      <div className="rounded-xl border border-slate-800/90 bg-navy-900/80 p-4 text-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-slate-200 font-semibold">
            <MapPin className="h-4 w-4 text-cyan-400" aria-hidden="true" />
            Grid-Cell &amp; Regional Inspector
          </div>
          <span className="rounded-full border border-emerald-500/35 bg-emerald-500/10 px-2.5 py-0.5 text-[10px] text-emerald-300">
            Active Region: {selectedRegion}
          </span>
        </div>
        <p className="mt-2 text-[11px] text-slate-400">
          Click any 1°×1° cell on the spatial map to inspect all six atmospheric variables (°C, mm/day,
          m/s speed &amp; direction, hPa, kg/m²) from the live model rollout at that coordinate.
        </p>
      </div>
    );
  }

  const d = extractCellWeatherDetails(activeState3d, selectedCell, baselineState3d);
  const regionLabel =
    d.matchingRegions.length > 0
      ? d.matchingRegions.join(' · ')
      : `Coordinates Only (${selectedCell.lat.toFixed(1)}°N, ${selectedCell.lon.toFixed(1)}°E — outside 6 sub-region boxes)`;

  const fmtDelta = (val: number | undefined, unit: string, digits = 2) => {
    if (val === undefined) return null;
    const sign = val >= 0 ? '+' : '';
    return `${sign}${val.toFixed(digits)} ${unit}`;
  };

  return (
    <section
      className="rounded-xl border border-cyan-500/40 bg-navy-900/90 p-4 text-xs space-y-3"
      aria-label="Selected grid cell details"
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <div className="flex items-center gap-2">
            <MapPin className="h-4 w-4 text-cyan-400" aria-hidden="true" />
            <h3 className="text-sm font-semibold text-white">
              Grid Cell ({d.lat.toFixed(1)}°N, {d.lon.toFixed(1)}°E)
            </h3>
            <span className="rounded bg-cyan-500/15 px-2 py-0.5 font-mono text-[10px] text-cyan-300">
              {dayIdx < 0 ? 'D0 Input State' : `Day ${dayIdx + 1} Forecast`} · {scenarioLabel}
            </span>
          </div>
          <p className="mt-1 text-[11px] text-slate-400">
            Region context: <span className="text-slate-200">{regionLabel}</span>
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {onReturnToRegion && (
            <button
              type="button"
              onClick={() => {
                onClearCell();
                onReturnToRegion();
              }}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1 text-[11px] text-slate-200 hover:bg-slate-800"
            >
              <RotateCcw className="h-3 w-3" aria-hidden="true" />
              Return to {selectedRegion}
            </button>
          )}
          <button
            type="button"
            onClick={onClearCell}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1 text-[11px] text-slate-300 hover:bg-slate-800"
          >
            <X className="h-3 w-3" aria-hidden="true" />
            Clear Selection
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 lg:grid-cols-6">
        <div className="rounded-lg border border-slate-800 bg-slate-950/75 p-2.5">
          <div className="text-[10px] text-slate-400">Temperature (t2m)</div>
          <div className="mt-0.5 font-mono text-sm font-semibold text-amber-200">
            {d.temperatureC.toFixed(1)} °C
          </div>
          {d.deltas && (
            <div className="font-mono text-[10px] text-amber-300/90">
              Δ {fmtDelta(d.deltas.temperatureC, '°C')}
            </div>
          )}
        </div>

        <div className="rounded-lg border border-slate-800 bg-slate-950/75 p-2.5">
          <div className="text-[10px] text-slate-400">Rainfall (tp)</div>
          <div className="mt-0.5 font-mono text-sm font-semibold text-cyan-300">
            {d.rainfallMmDay.toFixed(2)} mm/d
          </div>
          {d.deltas && (
            <div className="font-mono text-[10px] text-emerald-300">
              Δ {fmtDelta(d.deltas.rainfallMmDay, 'mm/d')}
            </div>
          )}
        </div>

        <div className="rounded-lg border border-slate-800 bg-slate-950/75 p-2.5">
          <div className="text-[10px] text-slate-400">Wind Speed</div>
          <div className="mt-0.5 font-mono text-sm font-semibold text-teal-300">
            {d.windSpeedMs.toFixed(2)} m/s
          </div>
          {d.deltas && (
            <div className="font-mono text-[10px] text-teal-300/90">
              Δ {fmtDelta(d.deltas.windSpeedMs, 'm/s')}
            </div>
          )}
        </div>

        <div className="rounded-lg border border-slate-800 bg-slate-950/75 p-2.5">
          <div className="flex items-center gap-1 text-[10px] text-slate-400">
            <Compass className="h-3 w-3 text-cyan-400" aria-hidden="true" />
            <span>Flow Toward</span>
          </div>
          <div className="mt-0.5 font-mono text-sm font-semibold text-slate-100">
            {d.windCompassToward} ({d.windDirectionDeg.toFixed(0)}°)
          </div>
          <div className="font-mono text-[10px] text-slate-400">
            u:{d.u10Ms.toFixed(1)} v:{d.v10Ms.toFixed(1)} m/s
          </div>
        </div>

        <div className="rounded-lg border border-slate-800 bg-slate-950/75 p-2.5">
          <div className="text-[10px] text-slate-400">Pressure (msl)</div>
          <div className="mt-0.5 font-mono text-sm font-semibold text-sky-200">
            {d.pressureHpa.toFixed(1)} hPa
          </div>
          {d.deltas && (
            <div className="font-mono text-[10px] text-sky-300">
              Δ {fmtDelta(d.deltas.pressureHpa, 'hPa')}
            </div>
          )}
        </div>

        <div className="rounded-lg border border-slate-800 bg-slate-950/75 p-2.5">
          <div className="text-[10px] text-slate-400">Moisture (tcwv)</div>
          <div className="mt-0.5 font-mono text-sm font-semibold text-emerald-200">
            {d.moistureKgM2.toFixed(1)} kg/m²
          </div>
          {d.deltas && (
            <div className="font-mono text-[10px] text-emerald-300">
              Δ {fmtDelta(d.deltas.moistureKgM2, 'kg/m²')}
            </div>
          )}
        </div>
      </div>

      <p className="text-[10px] text-slate-400">
        Vector convention: {WIND_DIRECTION_CONVENTION}. Values come directly from the 32×36 model
        grid at latIdx {selectedCell.latIdx}, lonIdx {selectedCell.lonIdx}.
      </p>
    </section>
  );
};
