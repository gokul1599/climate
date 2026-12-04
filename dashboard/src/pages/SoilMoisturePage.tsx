import React, { useCallback, useEffect, useState } from 'react';
import { Layers, RefreshCw } from 'lucide-react';
import { fetchSoilMoistureOverview } from '../services/api';
import type { SoilMoistureOverviewResponse } from '../types/climate';
import { LoadingSkeleton } from '../components/LoadingSkeleton';
import { ErrorState } from '../components/ErrorState';

interface SoilMoisturePageProps {
  selectedLocationKey: string;
}

export const SoilMoisturePage: React.FC<SoilMoisturePageProps> = ({ selectedLocationKey }) => {
  const [data, setData] = useState<SoilMoistureOverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async (locKey: string) => {
    setLoading(true);
    setError(null);
    try {
      setData(await fetchSoilMoistureOverview(locKey));
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load Soil Moisture Intelligence');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData(selectedLocationKey);
  }, [selectedLocationKey, loadData]);

  if (loading && !data) return <LoadingSkeleton />;
  if (error && !data) return <ErrorState title="Soil Moisture Unavailable" message={error} onRetry={() => void loadData(selectedLocationKey)} />;
  if (!data) return null;

  return (
    <div className="space-y-5">
      <section className="mv-glass rounded-xl p-4 sm:p-5 space-y-2">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <Layers className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
              <h2 className="font-display text-base font-semibold text-[#DCE4DF]">
                Soil Moisture Intelligence — Reanalysis vs. Satellite Surface Retrievals
              </h2>
              <span
                data-testid="soil-separation-badge"
                className="rounded-full border border-[#C7F36B]/35 bg-[#C7F36B]/10 px-2.5 py-0.5 text-[10px] font-medium text-[#C7F36B]"
              >
                ERA5-Land Reanalysis ≠ SMAP 0–5 cm Surface Retrieval
              </span>
            </div>
            <p className="mt-1 text-xs text-[#AAB6AF]">{data.scientific_note}</p>
          </div>
          <button
            type="button"
            onClick={() => void loadData(selectedLocationKey)}
            disabled={loading}
            className="inline-flex min-h-[34px] items-center gap-1.5 rounded-lg border border-[rgba(220,228,223,0.18)] bg-[#0D1210] px-3 py-1.5 text-xs font-medium text-[#DCE4DF] hover:border-[#C7F36B]/40 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} aria-hidden="true" />
            Refresh Soil Data
          </button>
        </div>
      </section>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {data.products.map((prod) => (
          <section key={prod.product_id} className="mv-glass rounded-xl p-4 space-y-3">
            <div className="flex items-start justify-between gap-2">
              <div>
                <h3 className="font-display text-sm font-semibold text-[#DCE4DF]">{prod.product_id}</h3>
                <span className="text-[10px] font-mono text-[#C7F36B]">{prod.product_type}</span>
              </div>
              <span className="rounded-full border border-amber-400/40 bg-amber-500/15 px-2 py-0.5 text-[10px] text-amber-200">
                {prod.access_status}
              </span>
            </div>
            <p className="text-xs text-[#AAB6AF]">{prod.note}</p>
            {prod.layers && (
              <div className="space-y-1">
                {prod.layers.map((ly) => (
                  <div
                    key={ly.variable}
                    className="flex items-center justify-between rounded bg-[#080B0A]/80 px-2.5 py-1.5 text-xs"
                  >
                    <span>
                      {ly.variable} ({ly.depth_cm}) {ly.is_root_zone ? '· Root Zone' : '· Surface'}
                    </span>
                    <span className="font-mono text-[#AAB6AF]">{ly.value ?? '—'} {ly.unit}</span>
                  </div>
                ))}
              </div>
            )}
          </section>
        ))}
      </div>

      <section className="mv-glass rounded-xl p-4 sm:p-5 space-y-2">
        <div className="flex items-center justify-between">
          <h3 className="font-display text-sm font-semibold text-[#DCE4DF]">Historical Soil Moisture Anomaly &amp; Percentiles</h3>
          <span className="rounded-full border border-amber-400/40 bg-amber-500/15 px-2.5 py-0.5 text-[10px] text-amber-200">
            {data.anomaly_status.status} ({data.anomaly_status.sample_years}/{data.anomaly_status.min_required_years} yrs)
          </span>
        </div>
        <p className="text-xs text-[#AAB6AF]">{data.anomaly_status.reason}</p>
      </section>
    </div>
  );
};
