import React, { useCallback, useEffect, useState } from 'react';
import { Droplets, RefreshCw, Waves } from 'lucide-react';
import { fetchHydrologyOverview } from '../services/api';
import type { HydrologyOverviewResponse } from '../types/climate';
import { LoadingSkeleton } from '../components/LoadingSkeleton';
import { ErrorState } from '../components/ErrorState';

export const HydrologyPage: React.FC = () => {
  const [data, setData] = useState<HydrologyOverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await fetchHydrologyOverview());
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load Hydrology Intelligence');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  if (loading && !data) return <LoadingSkeleton />;
  if (error && !data) return <ErrorState title="Hydrology Unavailable" message={error} onRetry={() => void loadData()} />;
  if (!data) return null;

  return (
    <div className="space-y-5">
      <section className="mv-glass rounded-xl p-4 sm:p-5 space-y-2">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <Waves className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
              <h2 className="font-display text-base font-semibold text-[#DCE4DF]">
                Hydrology &amp; Water Intelligence — Rivers, Basins &amp; Reservoirs
              </h2>
              <span
                data-testid="hydrology-provider-badge"
                className="rounded-full border border-amber-400/40 bg-amber-500/15 px-2.5 py-0.5 text-[10px] font-medium text-amber-200"
              >
                {data.provider_status.access_status}
              </span>
            </div>
            <p className="mt-1 text-xs text-[#AAB6AF]">{data.provider_status.note}</p>
          </div>
          <button
            type="button"
            onClick={() => void loadData()}
            disabled={loading}
            className="inline-flex min-h-[34px] items-center gap-1.5 rounded-lg border border-[rgba(220,228,223,0.18)] bg-[#0D1210] px-3 py-1.5 text-xs font-medium text-[#DCE4DF] hover:border-[#C7F36B]/40 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} aria-hidden="true" />
            Refresh Hydrology
          </button>
        </div>
      </section>

      <section className="mv-glass rounded-xl p-4 sm:p-5 space-y-3">
        <h3 className="font-display text-sm font-semibold text-[#DCE4DF]">
          CWC Reference River Stations (Stage vs. Discharge Separated)
        </h3>
        <div className="overflow-x-auto rounded-lg border border-[rgba(220,228,223,0.12)]">
          <table className="w-full text-left text-xs text-[#DCE4DF]">
            <thead className="bg-[#080B0A] text-[10px] uppercase tracking-wider text-[#AAB6AF]">
              <tr>
                <th className="px-3 py-2">Station</th>
                <th className="px-3 py-2">River / Basin</th>
                <th className="px-3 py-2">Danger Level (m)</th>
                <th className="px-3 py-2">Stage (m)</th>
                <th className="px-3 py-2">Discharge (m³/s)</th>
                <th className="px-3 py-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[rgba(220,228,223,0.08)] font-mono tabular-nums">
              {data.stations.map((s) => (
                <tr key={s.station_id}>
                  <td className="px-3 py-2 font-sans font-medium">{s.station_name}</td>
                  <td className="px-3 py-2 font-sans">{s.river} · {s.major_basin}</td>
                  <td className="px-3 py-2">{s.official_danger_level_m ?? '—'}</td>
                  <td className="px-3 py-2">{s.latest_river_level_m ?? '—'}</td>
                  <td className="px-3 py-2">{s.latest_discharge_m3_s ?? '—'}</td>
                  <td className="px-3 py-2 text-amber-200">{s.telemetry_status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="mv-glass rounded-xl p-4 sm:p-5 space-y-3">
        <h3 className="font-display text-sm font-semibold text-[#DCE4DF] flex items-center gap-1.5">
          <Droplets className="h-4 w-4 text-sky-300" aria-hidden="true" />
          CWC Reservoir Storage Registry (Manual Daily — Not Real-Time Telemetry)
        </h3>
        <div className="overflow-x-auto rounded-lg border border-[rgba(220,228,223,0.12)]">
          <table className="w-full text-left text-xs text-[#DCE4DF]">
            <thead className="bg-[#080B0A] text-[10px] uppercase tracking-wider text-[#AAB6AF]">
              <tr>
                <th className="px-3 py-2">Reservoir</th>
                <th className="px-3 py-2">Basin / State</th>
                <th className="px-3 py-2">Capacity (BCM)</th>
                <th className="px-3 py-2">Live Storage (BCM)</th>
                <th className="px-3 py-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[rgba(220,228,223,0.08)] font-mono tabular-nums">
              {data.reservoirs.map((r) => (
                <tr key={r.reservoir_id}>
                  <td className="px-3 py-2 font-sans font-medium">{r.reservoir_name}</td>
                  <td className="px-3 py-2 font-sans">{r.river_basin} · {r.state}</td>
                  <td className="px-3 py-2">{r.full_capacity_bcm?.toFixed(3) ?? '—'}</td>
                  <td className="px-3 py-2">{r.live_storage_bcm ?? '—'}</td>
                  <td className="px-3 py-2 text-amber-200">{r.storage_status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="text-[11px] text-[#AAB6AF]">{data.flood_intelligence.scientific_note}</p>
      </section>
    </div>
  );
};
