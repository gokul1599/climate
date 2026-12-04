import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  CloudLightning,
  Flame,
  RefreshCw,
  ShieldAlert,
  Snowflake,
  Sun,
} from 'lucide-react';
import { fetchHazardsSummary } from '../services/api';
import type {
  ExtremeEventsSummaryResponse,
  ScientificClassification,
} from '../types/climate';
import { LoadingSkeleton } from '../components/LoadingSkeleton';
import { ErrorState } from '../components/ErrorState';

const CLASS_BADGE: Record<ScientificClassification, string> = {
  OFFICIAL_SOURCE: 'border-emerald-400/40 bg-emerald-500/15 text-emerald-200',
  OBSERVED: 'border-emerald-400/40 bg-emerald-500/15 text-emerald-200',
  MODEL_FORECAST: 'border-sky-400/40 bg-sky-500/15 text-sky-200',
  DERIVED_INDICATOR: 'border-[#C7F36B]/40 bg-[#C7F36B]/12 text-[#C7F36B]',
  HISTORICAL_ANALYSIS: 'border-indigo-400/40 bg-indigo-500/15 text-indigo-200',
  EXPERIMENTAL_RISK: 'border-amber-400/40 bg-amber-500/15 text-amber-200',
  INSUFFICIENT_DATA: 'border-amber-400/40 bg-amber-500/15 text-amber-200',
};

export const ExtremeEventsPage: React.FC = () => {
  const [data, setData] = useState<ExtremeEventsSummaryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadHazards = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchHazardsSummary();
      setData(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load Extreme Event Intelligence');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadHazards();
  }, [loadHazards]);

  if (loading && !data) {
    return <LoadingSkeleton />;
  }

  if (error && !data) {
    return (
      <ErrorState
        title="Extreme Event Intelligence Unavailable"
        message={error}
        onRetry={() => void loadHazards()}
      />
    );
  }

  if (!data) return null;

  return (
    <div className="space-y-5">
      {/* Header */}
      <section className="mv-glass rounded-xl p-4 sm:p-5 space-y-2">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
              <h2 className="font-display text-base font-semibold text-[#DCE4DF]">
                Extreme Event Intelligence — Unified Hazard & Warning Monitor
              </h2>
              <span
                data-testid="hazards-separation-badge"
                className="rounded-full border border-amber-400/40 bg-amber-500/15 px-2.5 py-0.5 text-[10px] font-medium text-amber-200"
              >
                LIVE_POINT_FORECAST · Official IMD Authority vs. Experimental Model Signals
              </span>
            </div>
            <p className="mt-1 text-xs text-[#AAB6AF]">{data.disclaimer}</p>
          </div>
          <button
            type="button"
            onClick={() => void loadHazards()}
            disabled={loading}
            className="inline-flex min-h-[34px] items-center gap-1.5 rounded-lg border border-[rgba(220,228,223,0.18)] bg-[#0D1210] px-3 py-1.5 text-xs font-medium text-[#DCE4DF] hover:border-[#C7F36B]/40 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} aria-hidden="true" />
            Refresh Hazards
          </button>
        </div>
      </section>

      {/* Official IMD Warnings & Cyclone Intelligence */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <section className="mv-glass rounded-xl p-4 sm:p-5 space-y-2">
          <div className="flex items-center justify-between">
            <h3 className="font-display text-sm font-semibold text-[#DCE4DF] flex items-center gap-1.5">
              <ShieldAlert className="h-4 w-4 text-emerald-300" aria-hidden="true" />
              Official IMD Warnings
            </h3>
            <span className={`rounded-full border px-2 py-0.5 text-[10px] ${CLASS_BADGE.INSUFFICIENT_DATA}`}>
              {data.official_warnings_status.imd_configured ? 'IMD LIVE' : 'IMD NOT_CONFIGURED'}
            </span>
          </div>
          <p className="text-xs text-[#AAB6AF]">{data.official_warnings_status.status_message}</p>
        </section>

        <section className="mv-glass rounded-xl p-4 sm:p-5 space-y-2">
          <div className="flex items-center justify-between">
            <h3 className="font-display text-sm font-semibold text-[#DCE4DF] flex items-center gap-1.5">
              <CloudLightning className="h-4 w-4 text-sky-300" aria-hidden="true" />
              Cyclone Intelligence (North Indian Ocean)
            </h3>
            <span className={`rounded-full border px-2 py-0.5 text-[10px] ${CLASS_BADGE[data.cyclones.classification]}`}>
              {data.cyclones.classification}
            </span>
          </div>
          <p className="text-xs text-[#AAB6AF]">{data.cyclones.status_message}</p>
        </section>
      </div>

      {/* Unified Hazard Events Timeline */}
      <section className="mv-glass rounded-xl p-4 sm:p-5 space-y-3">
        <h3 className="font-display text-sm font-semibold text-[#DCE4DF]">
          Unified Hazard Events & Lifecycle ({data.unified_events.length})
        </h3>
        {data.unified_events.length === 0 ? (
          <p className="text-xs text-[#AAB6AF]">
            No active extreme-rainfall model signals (&gt;= 64.5 mm/24h) or official hazard events in the current horizon.
          </p>
        ) : (
          <div className="space-y-2">
            {data.unified_events.map((ev) => (
              <div
                key={ev.event_id}
                className="rounded-lg border border-amber-400/25 bg-[#080B0A]/80 p-3 space-y-1"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-[#DCE4DF]">{ev.title}</span>
                  <div className="flex items-center gap-1.5">
                    <span className={`rounded-full border px-2 py-0.5 text-[10px] ${CLASS_BADGE[ev.classification]}`}>
                      {ev.classification}
                    </span>
                    <span className="rounded-full border border-[rgba(220,228,223,0.2)] px-2 py-0.5 text-[10px] text-[#AAB6AF]">
                      {ev.lifecycle_state}
                    </span>
                  </div>
                </div>
                <p className="text-[11px] text-amber-200">{ev.disclaimer}</p>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Extreme 24h Rainfall & Heatwave / Coldwave */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <section className="mv-glass rounded-xl p-4 sm:p-5 space-y-3">
          <h3 className="font-display text-sm font-semibold text-[#DCE4DF]">
            24h Peak Forecast Rainfall (IMD 64.5 / 115.6 / 204.5 mm Criteria)
          </h3>
          <div className="overflow-x-auto rounded-lg border border-[rgba(220,228,223,0.12)]">
            <table className="w-full text-left text-xs text-[#DCE4DF]">
              <thead className="bg-[#080B0A] text-[10px] uppercase tracking-wider text-[#AAB6AF]">
                <tr>
                  <th className="px-3 py-2">City</th>
                  <th className="px-3 py-2">Max 24h (mm)</th>
                  <th className="px-3 py-2">Category</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[rgba(220,228,223,0.08)] font-mono tabular-nums">
                {data.extreme_rainfall.slice(0, 6).map((r) => (
                  <tr key={r.location_key}>
                    <td className="px-3 py-2 font-sans">{r.canonical_name}</td>
                    <td className="px-3 py-2">{r.max_24h_mm.toFixed(1)}</td>
                    <td className="px-3 py-2">{r.category}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="mv-glass rounded-xl p-4 sm:p-5 space-y-3">
          <h3 className="font-display text-sm font-semibold text-[#DCE4DF] flex items-center gap-1.5">
            <Flame className="h-4 w-4 text-orange-300" aria-hidden="true" />
            Heatwave &amp; <Snowflake className="h-4 w-4 text-cyan-300" aria-hidden="true" /> Cold-Wave Screen
          </h3>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            <div className="rounded-lg border border-[rgba(220,228,223,0.12)] bg-[#080B0A]/80 p-3">
              <div className="text-[11px] font-semibold text-orange-200 mb-1">Warmest Forecast Tmax</div>
              {data.heatwave.slice(0, 4).map((h) => (
                <div key={h.location_key} className="flex justify-between text-xs py-0.5">
                  <span>{h.canonical_name}</span>
                  <span className="font-mono">{h.forecast_tmax_c.toFixed(1)}°C ({h.category})</span>
                </div>
              ))}
            </div>
            <div className="rounded-lg border border-[rgba(220,228,223,0.12)] bg-[#080B0A]/80 p-3">
              <div className="text-[11px] font-semibold text-cyan-200 mb-1">Coolest Forecast Tmin</div>
              {data.coldwave.slice(0, 4).map((c) => (
                <div key={c.location_key} className="flex justify-between text-xs py-0.5">
                  <span>{c.canonical_name}</span>
                  <span className="font-mono">{c.forecast_tmin_c.toFixed(1)}°C ({c.category})</span>
                </div>
              ))}
            </div>
          </div>
        </section>
      </div>

      {/* Drought SPI Foundation */}
      <section className="mv-glass rounded-xl p-4 sm:p-5 space-y-2">
        <div className="flex items-center justify-between">
          <h3 className="font-display text-sm font-semibold text-[#DCE4DF] flex items-center gap-1.5">
            <Sun className="h-4 w-4 text-amber-300" aria-hidden="true" />
            Drought Monitoring &amp; Standardized Precipitation Index (SPI)
          </h3>
          <span className={`rounded-full border px-2 py-0.5 text-[10px] ${CLASS_BADGE[data.drought.classification]}`}>
            {data.drought.spi_1m.status} ({data.drought.spi_1m.sample_years}/{data.drought.spi_1m.min_required_years} yrs)
          </span>
        </div>
        <p className="text-xs text-[#AAB6AF]">{data.drought.spi_1m.reason}</p>
        <p className="text-[11px] text-[#7D8A82]">
          Distribution: {data.drought.spi_1m.distribution} · Soil Moisture: {data.drought.soil_moisture_status}
        </p>
      </section>
    </div>
  );
};
