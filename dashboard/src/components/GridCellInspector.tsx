import React from 'react';
import { Compass, MapPin, RotateCcw, X } from 'lucide-react';
import { GridCellSelection, LocationMapMarker } from '../types/climate';
import { extractCellWeatherDetails, WIND_DIRECTION_CONVENTION } from '../utils/climateDisplay';
import {
  generateRollingForecastDates,
  getRollingDayForIndex,
  RollingForecastDay,
} from '../utils/rollingTimeline';

interface GridCellInspectorProps {
  selectedCell: GridCellSelection | null;
  selectedRegion: string;
  dayIdx: number;
  rollingDays?: RollingForecastDay[];
  activeState3d: number[][][] | null;
  baselineState3d?: number[][][] | null;
  scenarioLabel: string;
  locationMarkers?: LocationMapMarker[];
  onClearCell: () => void;
  onReturnToRegion?: () => void;
}

export const GridCellInspector: React.FC<GridCellInspectorProps> = ({
  selectedCell,
  selectedRegion,
  dayIdx,
  rollingDays,
  activeState3d,
  baselineState3d,
  scenarioLabel,
  locationMarkers = [],
  onClearCell,
  onReturnToRegion,
}) => {
  if (!selectedCell || !activeState3d) {
    return (
      <div className="mv-glass rounded-xl p-4 text-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 font-display font-semibold text-[#DCE4DF]">
            <MapPin className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
            Grid-Cell &amp; Regional Inspector
          </div>
          <span className="rounded-full border border-[#C7F36B]/35 bg-[#C7F36B]/10 px-2.5 py-0.5 text-[10px] text-[#C7F36B]">
            Active Region: {selectedRegion}
          </span>
        </div>
        <p className="mt-2 text-[11px] text-[#AAB6AF]">
          Click any 1°×1° cell on the spatial map to inspect all six atmospheric variables (°C, mm/day,
          m/s speed &amp; direction, hPa, kg/m²) from the live model rollout at that coordinate.
        </p>
      </div>
    );
  }

  const d = extractCellWeatherDetails(activeState3d, selectedCell, baselineState3d);
  const matchingPins = locationMarkers.filter(
    (mk) => mk.latIdx === selectedCell.latIdx && mk.lonIdx === selectedCell.lonIdx,
  );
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
      className="mv-glass-active rounded-xl p-4 text-xs space-y-3"
      aria-label="Selected grid cell details"
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <div className="flex items-center gap-2">
            <MapPin className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
            <h3 className="font-display text-sm font-semibold text-[#DCE4DF] tabular-nums">
              Grid Cell ({d.lat.toFixed(1)}°N, {d.lon.toFixed(1)}°E)
            </h3>
            <span className="rounded border border-[#C7F36B]/30 bg-[#C7F36B]/12 px-2 py-0.5 font-mono text-[10px] text-[#C7F36B]">
              {dayIdx < 0
                ? 'D0 Input State'
                : (() => {
                    const effective =
                      rollingDays && rollingDays.length > dayIdx
                        ? rollingDays
                        : generateRollingForecastDates(new Date(), Math.max(10, dayIdx + 1));
                    const activeDay = getRollingDayForIndex(effective, dayIdx);
                    return activeDay
                      ? `Day ${dayIdx + 1} (${activeDay.shortDate}) Forecast`
                      : `Day ${dayIdx + 1} Forecast`;
                  })()}{' '}
              · {scenarioLabel}
            </span>
          </div>
          <p className="mt-1 text-[11px] text-[#AAB6AF]">
            Region context: <span className="text-[#DCE4DF]">{regionLabel}</span>
          </p>
          {matchingPins.length > 0 && (
            <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
              {matchingPins.map((pin) => (
                <span
                  key={pin.key}
                  className="inline-flex items-center gap-1 rounded-full border border-[#C7F36B]/45 bg-[#C7F36B]/14 px-2 py-0.5 text-[10px] font-medium text-[#C7F36B]"
                >
                  {pin.label} ({pin.state}) · {pin.role === 'user' ? 'Your Location' : pin.role} ·{' '}
                  {pin.distanceKm.toFixed(0)} km ({pin.confidence})
                </span>
              ))}
            </div>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {onReturnToRegion && (
            <button
              type="button"
              onClick={() => {
                onClearCell();
                onReturnToRegion();
              }}
              className="inline-flex items-center gap-1 rounded-lg border border-[rgba(220,228,223,0.16)] bg-[#111815] px-2.5 py-1 text-[11px] text-[#DCE4DF] hover:border-[#C7F36B]/45 hover:bg-[rgba(220,228,223,0.08)]"
            >
              <RotateCcw className="h-3 w-3" aria-hidden="true" />
              Return to {selectedRegion}
            </button>
          )}
          <button
            type="button"
            onClick={onClearCell}
            className="inline-flex items-center gap-1 rounded-lg border border-[rgba(220,228,223,0.16)] bg-[#111815] px-2.5 py-1 text-[11px] text-[#AAB6AF] hover:bg-[rgba(220,228,223,0.08)] hover:text-[#DCE4DF]"
          >
            <X className="h-3 w-3" aria-hidden="true" />
            Clear Selection
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 lg:grid-cols-6">
        <div className="mv-panel rounded-lg p-2.5">
          <div className="text-[10px] text-[#AAB6AF]">Temperature (t2m)</div>
          <div className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-amber-200">
            {d.temperatureC.toFixed(1)} °C
          </div>
          {d.deltas && (
            <div className="font-mono text-[10px] tabular-nums text-amber-300/90">
              Δ {fmtDelta(d.deltas.temperatureC, '°C')}
            </div>
          )}
        </div>

        <div className="mv-panel rounded-lg p-2.5">
          <div className="text-[10px] text-[#AAB6AF]">Rainfall (tp)</div>
          <div className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-[#C7F36B]">
            {d.rainfallMmDay.toFixed(2)} mm/d
          </div>
          {d.deltas && (
            <div className="font-mono text-[10px] tabular-nums text-[#D9FF89]">
              Δ {fmtDelta(d.deltas.rainfallMmDay, 'mm/d')}
            </div>
          )}
        </div>

        <div className="mv-panel rounded-lg p-2.5">
          <div className="text-[10px] text-[#AAB6AF]">Wind Speed</div>
          <div className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-[#DCE4DF]">
            {d.windSpeedMs.toFixed(2)} m/s
          </div>
          {d.deltas && (
            <div className="font-mono text-[10px] tabular-nums text-[#C7F36B]">
              Δ {fmtDelta(d.deltas.windSpeedMs, 'm/s')}
            </div>
          )}
        </div>

        <div className="mv-panel rounded-lg p-2.5">
          <div className="flex items-center gap-1 text-[10px] text-[#AAB6AF]">
            <Compass className="h-3 w-3 text-[#C7F36B]" aria-hidden="true" />
            <span>Flow Toward</span>
          </div>
          <div className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-[#DCE4DF]">
            {d.windCompassToward} ({d.windDirectionDeg.toFixed(0)}°)
          </div>
          <div className="font-mono text-[10px] tabular-nums text-[#AAB6AF]">
            u:{d.u10Ms.toFixed(1)} v:{d.v10Ms.toFixed(1)} m/s
          </div>
        </div>

        <div className="mv-panel rounded-lg p-2.5">
          <div className="text-[10px] text-[#AAB6AF]">Pressure (msl)</div>
          <div className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-[#DCE4DF]">
            {d.pressureHpa.toFixed(1)} hPa
          </div>
          {d.deltas && (
            <div className="font-mono text-[10px] tabular-nums text-[#AAB6AF]">
              Δ {fmtDelta(d.deltas.pressureHpa, 'hPa')}
            </div>
          )}
        </div>

        <div className="mv-panel rounded-lg p-2.5">
          <div className="text-[10px] text-[#AAB6AF]">Moisture (tcwv)</div>
          <div className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-[#C7F36B]">
            {d.moistureKgM2.toFixed(1)} kg/m²
          </div>
          {d.deltas && (
            <div className="font-mono text-[10px] tabular-nums text-[#D9FF89]">
              Δ {fmtDelta(d.deltas.moistureKgM2, 'kg/m²')}
            </div>
          )}
        </div>
      </div>

      <p className="text-[10px] text-[#AAB6AF]">
        Vector convention: {WIND_DIRECTION_CONVENTION}. Values come directly from the 32×36 model
        grid at latIdx {selectedCell.latIdx}, lonIdx {selectedCell.lonIdx}.
      </p>
    </section>
  );
};
