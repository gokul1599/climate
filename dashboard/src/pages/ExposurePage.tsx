import React, { useCallback, useEffect, useState } from 'react';
import { RefreshCw, Shield } from 'lucide-react';
import { fetchExposureOverview } from '../services/api';
import { LoadingSkeleton } from '../components/LoadingSkeleton';
import { ErrorState } from '../components/ErrorState';

export const ExposurePage: React.FC = () => {
  const [data, setData] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await fetchExposureOverview());
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load Exposure Intelligence');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  if (loading && !data) return <LoadingSkeleton />;
  if (error && !data) return <ErrorState title="Exposure Intelligence Unavailable" message={error} onRetry={() => void loadData()} />;
  if (!data) return null;

  const datasets = (data.datasets as Record<string, unknown>[]) ?? [];
  const intersections = (data.intersections as Record<string, unknown>[]) ?? [];

  return (
    <div className="space-y-5">
      <section className="mv-glass rounded-xl p-4 sm:p-5 space-y-2">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <Shield className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
              <h2 className="font-display text-base font-semibold text-[#DCE4DF]">
                Impact &amp; Exposure Intelligence — Hazard ≠ Exposure ≠ Vulnerability
              </h2>
              <span
                data-testid="exposure-separation-badge"
                className="rounded-full border border-[#C7F36B]/35 bg-[#C7F36B]/10 px-2.5 py-0.5 text-[10px] font-medium text-[#C7F36B]"
              >
                ESTIMATED_POPULATION_EXPOSURE · Non-Damage Disclosure
              </span>
            </div>
            <p className="mt-1 text-xs text-[#AAB6AF]">{String(data.scientific_note)}</p>
          </div>
          <button
            type="button"
            onClick={() => void loadData()}
            className="inline-flex min-h-[34px] items-center gap-1.5 rounded-lg border border-[rgba(220,228,223,0.18)] bg-[#0D1210] px-3 py-1.5 text-xs font-medium text-[#DCE4DF]"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Refresh Exposure
          </button>
        </div>
      </section>

      <section className="mv-glass rounded-xl p-4 sm:p-5 space-y-3">
        <h3 className="font-display text-sm font-semibold text-[#DCE4DF]">Registered Exposure Datasets (Vintage &amp; Licensing)</h3>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
          {datasets.map((d) => (
            <div key={String(d.dataset_id)} className="rounded-lg border border-[rgba(220,228,223,0.12)] bg-[#080B0A]/80 p-3 space-y-1">
              <div className="text-xs font-semibold text-[#DCE4DF]">{String(d.display_name)}</div>
              <div className="text-[11px] text-[#C7F36B] font-mono">Year: {String(d.reference_year)} · {String(d.spatial_resolution)}</div>
              <div className="text-[11px] text-[#AAB6AF]">Licence: {String(d.license_id)} · {String(d.attribution)}</div>
            </div>
          ))}
        </div>
      </section>

      <section className="mv-glass rounded-xl p-4 sm:p-5 space-y-3">
        <h3 className="font-display text-sm font-semibold text-[#DCE4DF]">
          Hazard–Exposure Intersections ({intersections.length})
        </h3>
        {intersections.length === 0 ? (
          <p className="text-xs text-[#AAB6AF]">No moderate/heavy rainfall hazard intersections in the current 24h forecast window.</p>
        ) : (
          <div className="space-y-2">
            {intersections.map((it) => (
              <div key={String(it.intersection_id)} className="rounded-lg border border-[rgba(220,228,223,0.12)] bg-[#080B0A]/80 p-3 text-xs space-y-1">
                <div className="font-semibold text-[#DCE4DF]">{String(it.hazard_title)}</div>
                <div className="text-[#AAB6AF]">{String(it.uncertainty_note)}</div>
                <div className="text-[11px] text-amber-200">{String(it.disclaimer)}</div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
};
