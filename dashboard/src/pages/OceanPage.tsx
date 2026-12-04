import React, { useCallback, useEffect, useState } from 'react';
import { Anchor, RefreshCw } from 'lucide-react';
import { fetchOceanOverview } from '../services/api';
import { LoadingSkeleton } from '../components/LoadingSkeleton';
import { ErrorState } from '../components/ErrorState';

export const OceanPage: React.FC = () => {
  const [data, setData] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await fetchOceanOverview());
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load Ocean Intelligence');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  if (loading && !data) return <LoadingSkeleton />;
  if (error && !data) return <ErrorState title="Ocean Intelligence Unavailable" message={error} onRetry={() => void loadData()} />;
  if (!data) return null;

  const products = (data.products as Record<string, unknown>[]) ?? [];
  const marine = (data.imd_marine_warnings as Record<string, unknown>) ?? {};

  return (
    <div className="space-y-5">
      <section className="mv-glass rounded-xl p-4 sm:p-5 space-y-2">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <Anchor className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
              <h2 className="font-display text-base font-semibold text-[#DCE4DF]">
                Ocean &amp; Coastal Intelligence — Arabian Sea, Bay of Bengal &amp; Indian Ocean
              </h2>
              <span
                data-testid="ocean-status-badge"
                className="rounded-full border border-amber-400/40 bg-amber-500/15 px-2.5 py-0.5 text-[10px] font-medium text-amber-200"
              >
                {String(data.access_status)}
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
            Refresh Ocean
          </button>
        </div>
      </section>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {products.map((p) => (
          <section key={String(p.product_id)} className="mv-glass rounded-xl p-4 space-y-2">
            <h3 className="font-display text-sm font-semibold text-[#DCE4DF]">{String(p.display_name)}</h3>
            <p className="text-xs font-mono text-[#C7F36B]">{String(p.product_id)}</p>
            <p className="text-xs text-[#AAB6AF]">
              Resolution: {String(p.spatial_resolution)} · Cadence: {String(p.temporal_resolution)} · Licence: {String(p.license)}
            </p>
            <p className="text-xs text-[#DCE4DF]">Variables: {(p.variables as string[]).join(', ')}</p>
          </section>
        ))}
      </div>

      <section className="mv-glass rounded-xl p-4 space-y-2">
        <h3 className="font-display text-sm font-semibold text-[#DCE4DF]">Official IMD Marine, Port &amp; Fishermen Warnings</h3>
        <p className="text-xs text-amber-200">{String(marine.status_message)}</p>
      </section>
    </div>
  );
};
