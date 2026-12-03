import React from 'react';
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { computeDomainDaySeries, computeRegionalTimeSeries, REGIONS } from '../services/api';
import { DisplayLayerMeta, GridCellSelection } from '../types/climate';
import {
  formatRollingHorizonRange,
  generateRollingForecastDates,
  RollingForecastDay,
} from '../utils/rollingTimeline';

interface ForecastChartsProps {
  normalRollout: number[][][][];
  perturbedRollout: number[][][][] | null;
  layer: DisplayLayerMeta;
  selectedRegionName: string;
  selectedCell: GridCellSelection | null;
  rollingDays?: RollingForecastDay[];
  onClearCell?: () => void;
  chartRef?: React.RefObject<HTMLDivElement>;
}

export const ForecastCharts: React.FC<ForecastChartsProps> = ({
  normalRollout,
  perturbedRollout,
  layer,
  selectedRegionName,
  selectedCell,
  rollingDays,
  onClearCell,
  chartRef,
}) => {
  const effectiveDays =
    rollingDays && rollingDays.length >= normalRollout.length
      ? rollingDays
      : generateRollingForecastDates(new Date(), normalRollout.length);
  const horizonRange = formatRollingHorizonRange(effectiveDays);
  const domainSeries = computeDomainDaySeries(
    normalRollout,
    perturbedRollout,
    layer.key,
    effectiveDays,
  );
  const windSeries = computeDomainDaySeries(
    normalRollout,
    perturbedRollout,
    'wind',
    effectiveDays,
  );
  const regionObj = REGIONS.find((r) => r.name === selectedRegionName) ?? REGIONS[0];
  const localSeries = computeRegionalTimeSeries(
    normalRollout,
    perturbedRollout,
    layer.key,
    regionObj.box,
    selectedCell,
    effectiveDays,
  );

  const envelopeData = domainSeries.map((d) => ({
    ...d,
    range: [d.normalMin, d.normalMax] as [number, number],
  }));

  return (
    <div ref={chartRef} className="grid grid-cols-1 gap-4 lg:grid-cols-2">
      {/* Chart 1: Domain Mean + Min/Max Envelope */}
      <div className="mv-glass rounded-xl p-4">
        <h3 className="mb-1 font-display text-xs font-semibold text-[#DCE4DF] sm:text-sm">
          Domain Mean &amp; Spread — {layer.label} ({layer.unit})
        </h3>
        <p className="mb-3 text-[11px] text-[#AAB6AF]">
          32×36 India domain mean alongside spatial min/max envelope across {horizonRange} ({layer.unit}).
        </p>
        <div className="h-56 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={envelopeData}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(220,228,223,0.12)" />
              <XAxis dataKey="label" stroke="#AAB6AF" fontSize={11} />
              <YAxis stroke="#AAB6AF" fontSize={11} domain={['auto', 'auto']} />
              <Tooltip
                contentStyle={{ backgroundColor: '#111815', borderColor: 'rgba(220,228,223,0.2)', color: '#DCE4DF', fontSize: 11 }}
              />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Area
                type="monotone"
                dataKey="range"
                name={`Prime Min–Max (${layer.unit})`}
                fill="#4F9EFF"
                fillOpacity={0.14}
                stroke="none"
              />
              <Line
                type="monotone"
                dataKey="normalMean"
                name={`Prime Mean (${layer.unit})`}
                stroke="#C7F36B"
                strokeWidth={2}
                dot={{ r: 3 }}
              />
              {perturbedRollout && (
                <Line
                  type="monotone"
                  dataKey="perturbedMean"
                  name={`Multiverse Mean (${layer.unit})`}
                  stroke="#F27D42"
                  strokeWidth={2}
                  dot={{ r: 3 }}
                />
              )}
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Chart 2: Precipitation Mean & Peak */}
      <div className="mv-glass rounded-xl p-4">
        <h3 className="mb-1 font-display text-xs font-semibold text-[#DCE4DF] sm:text-sm">
          Precipitation Intensity — Peak &amp; Mean (mm/day)
        </h3>
        <p className="mb-3 text-[11px] text-[#AAB6AF]">
          Daily grid maximum and domain average precipitation rate evolution.
        </p>
        <div className="h-56 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={domainSeries}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(220,228,223,0.12)" />
              <XAxis dataKey="label" stroke="#AAB6AF" fontSize={11} />
              <YAxis stroke="#AAB6AF" fontSize={11} domain={['auto', 'auto']} />
              <Tooltip
                contentStyle={{ backgroundColor: '#111815', borderColor: 'rgba(220,228,223,0.2)', color: '#DCE4DF', fontSize: 11 }}
              />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Line
                type="monotone"
                dataKey="normalPeakRain"
                name="Prime Peak Rain (mm/d)"
                stroke="#C7F36B"
                strokeWidth={2}
                dot={{ r: 3 }}
              />
              {perturbedRollout && (
                <Line
                  type="monotone"
                  dataKey="perturbedPeakRain"
                  name="Multiverse Peak Rain (mm/d)"
                  stroke="#fb7185"
                  strokeWidth={2}
                  dot={{ r: 3 }}
                />
              )}
              <Line
                type="monotone"
                dataKey="normalMeanRain"
                name="Prime Mean Rain (mm/d)"
                stroke="#2292B3"
                strokeWidth={1.5}
                strokeDasharray="4 2"
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Chart 3: Selected Region or Grid Cell Time Series */}
      <div className="mv-glass rounded-xl p-4">
        <div className="mb-1 flex items-center justify-between gap-2">
          <h3 className="font-display text-xs font-semibold text-[#DCE4DF] sm:text-sm">
            {selectedCell
              ? `Grid Cell (${selectedCell.lat.toFixed(1)}°N, ${selectedCell.lon.toFixed(1)}°E) — ${layer.shortLabel} (${layer.unit})`
              : `Regional Mean (${regionObj.name}) — ${layer.shortLabel} (${layer.unit})`}
          </h3>
          {selectedCell && onClearCell && (
            <button
              type="button"
              onClick={onClearCell}
              className="rounded-lg border border-[rgba(220,228,223,0.16)] bg-[#111815] px-2.5 py-0.5 text-[10px] text-[#DCE4DF] hover:border-[#C7F36B]/45 hover:bg-[rgba(220,228,223,0.08)]"
            >
              Use Region Mean
            </button>
          )}
        </div>
        <p className="mb-3 text-[11px] text-[#AAB6AF]">
          {selectedCell
            ? 'Time series at the selected 1°×1° grid cell.'
            : 'Click any cell on the Forecast Map to inspect its individual multi-day trajectory.'}
        </p>
        <div className="h-56 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={localSeries}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(220,228,223,0.12)" />
              <XAxis dataKey="label" stroke="#AAB6AF" fontSize={11} />
              <YAxis stroke="#AAB6AF" fontSize={11} domain={['auto', 'auto']} />
              <Tooltip
                contentStyle={{ backgroundColor: '#111815', borderColor: 'rgba(220,228,223,0.2)', color: '#DCE4DF', fontSize: 11 }}
              />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Line
                type="monotone"
                dataKey="normalValue"
                name={`Prime (${layer.unit})`}
                stroke="#C7F36B"
                strokeWidth={2}
                dot={{ r: 3 }}
              />
              {perturbedRollout && (
                <Line
                  type="monotone"
                  dataKey="perturbedValue"
                  name={`Multiverse (${layer.unit})`}
                  stroke="#F27D42"
                  strokeWidth={2}
                  dot={{ r: 3 }}
                />
              )}
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Chart 4: Wind Speed Evolution (m/s) + Anomaly */}
      <div className="mv-glass rounded-xl p-4">
        <h3 className="mb-1 font-display text-xs font-semibold text-[#DCE4DF] sm:text-sm">
          {perturbedRollout
            ? `Scenario Anomaly Evolution (Multiverse − Prime, ${layer.unit})`
            : '10m Wind Speed Evolution — Mean & Domain Max (m/s)'}
        </h3>
        <p className="mb-3 text-[11px] text-[#AAB6AF]">
          {perturbedRollout
            ? `Domain-wide & local ${layer.shortLabel} response trajectory (${layer.unit}).`
            : 'Combined surface wind magnitude sqrt(u10² + v10²) across forecast horizon.'}
        </p>
        <div className="h-56 w-full">
          {perturbedRollout ? (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart
                data={domainSeries.map((d, i) => ({
                  label: d.label,
                  domainAnomaly: d.anomalyMean ?? 0,
                  localAnomaly: localSeries[i]?.anomaly ?? 0,
                }))}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(220,228,223,0.12)" />
                <XAxis dataKey="label" stroke="#AAB6AF" fontSize={11} />
                <YAxis stroke="#AAB6AF" fontSize={11} domain={['auto', 'auto']} />
                <ReferenceLine y={0} stroke="#69766F" strokeDasharray="3 3" />
                <Tooltip
                  contentStyle={{ backgroundColor: '#111815', borderColor: 'rgba(220,228,223,0.2)', color: '#DCE4DF', fontSize: 11 }}
                />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Line
                  type="monotone"
                  dataKey="domainAnomaly"
                  name={`Domain Δ (${layer.unit})`}
                  stroke="#4F9EFF"
                  strokeWidth={2}
                  dot={{ r: 3 }}
                />
                <Line
                  type="monotone"
                  dataKey="localAnomaly"
                  name={`${selectedCell ? 'Cell' : regionObj.name} Δ (${layer.unit})`}
                  stroke="#F27D42"
                  strokeWidth={2}
                  dot={{ r: 3 }}
                />
              </LineChart>
            </ResponsiveContainer>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={windSeries}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(220,228,223,0.12)" />
                <XAxis dataKey="label" stroke="#AAB6AF" fontSize={11} />
                <YAxis stroke="#AAB6AF" fontSize={11} domain={['auto', 'auto']} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#111815', borderColor: 'rgba(220,228,223,0.2)', color: '#DCE4DF', fontSize: 11 }}
                />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Line
                  type="monotone"
                  dataKey="normalMean"
                  name="Domain Mean Wind (m/s)"
                  stroke="#54B5A9"
                  strokeWidth={2}
                  dot={{ r: 3 }}
                />
                <Line
                  type="monotone"
                  dataKey="normalMax"
                  name="Domain Peak Wind (m/s)"
                  stroke="#F0DA70"
                  strokeWidth={1.8}
                  strokeDasharray="4 2"
                />
              </LineChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>

      {/* Chart 5: Combined Wind Speed Evolution (always available during Perturbed comparison too) */}
      {perturbedRollout && (
        <div className="mv-glass rounded-xl p-4 lg:col-span-2">
          <h3 className="mb-1 font-display text-xs font-semibold text-[#DCE4DF] sm:text-sm">
            10m Wind Speed Evolution — Prime vs Multiverse (m/s)
          </h3>
          <p className="mb-3 text-[11px] text-[#AAB6AF]">
            Combined 10m wind speed sqrt(u10² + v10²) domain mean across forecast days.
          </p>
          <div className="h-52 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={windSeries}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(220,228,223,0.12)" />
                <XAxis dataKey="label" stroke="#AAB6AF" fontSize={11} />
                <YAxis stroke="#AAB6AF" fontSize={11} domain={['auto', 'auto']} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#111815', borderColor: 'rgba(220,228,223,0.2)', color: '#DCE4DF', fontSize: 11 }}
                />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Line
                  type="monotone"
                  dataKey="normalMean"
                  name="Prime Mean Wind (m/s)"
                  stroke="#C7F36B"
                  strokeWidth={2}
                  dot={{ r: 3 }}
                />
                <Line
                  type="monotone"
                  dataKey="perturbedMean"
                  name="Multiverse Mean Wind (m/s)"
                  stroke="#f59e0b"
                  strokeWidth={2}
                  dot={{ r: 3 }}
                />
                <Line
                  type="monotone"
                  dataKey="normalMax"
                  name="Prime Peak Wind (m/s)"
                  stroke="#2dd4bf"
                  strokeWidth={1.5}
                  strokeDasharray="4 2"
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}
    </div>
  );
};
