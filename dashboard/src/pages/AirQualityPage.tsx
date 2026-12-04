import React, { useCallback, useEffect, useState } from 'react';
import { RefreshCw, Wind } from 'lucide-react';
import { fetchAirQualityOverview } from '../services/api';
import { LoadingSkeleton } from '../components/LoadingSkeleton';
import { ErrorState } from '../components/ErrorState';

export const AirQualityPage: React.FC = () => {
  const [data, setData] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await fetchAirQualityOverview());
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load Air Quality Intelligence');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  if (loading && !data) return <LoadingSkeleton />;
  if (error && !data) return <ErrorState title="Air Quality Unavailable" message={error} onRetry={() => void loadData()} />;
  if (!data) return null;

  const sources = (data.sources as Record<string, unknown>[]) ?? [];

  return (
    <div className="space-y-5">
      <section className="mv-glass rounded-xl p-4 sm:p-5 space-y-2">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <Wind className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
              <h2 className="font-display text-base font-semibold text-[#DCE4DF]">
                Air Quality &amp; Atmospheric Composition (CPCB National AQI + OpenAQ v3)
              </h2>
              <span
                data-testid="aq-method-badge"
                className="rounded-full border border-[#C7F36B]/35 bg-[#C7F36B]/10 px-2.5 py-0.5 text-[10px] font-medium text-[#C7F36B]"
              >
                Indian CPCB AQI Methodology · ≥3 Pollutants &amp; ≥16h Completeness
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
            Refresh AQ
          </button>
        </div>
      </section>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {sources.map((s) => (
          <section key={String(s.provider_id)} className="mv-glass rounded-xl p-4 space-y-2">
            <div className="flex items-center justify-between">
              <h3 className="font-display text-sm font-semibold text-[#DCE4DF]">{String(s.display_name)}</h3>
              <span className="rounded-full border border-amber-400/40 bg-amber-500/15 px-2 py-0.5 text-[10px] text-amber-200">
                {String(s.access_status)}
              </span>
            </div>
            <p className="text-xs text-[#C7F36B]">{String(s.authority)}</p>
            <p className="text-xs text-[#AAB6AF]">{String(s.note)}</p>
          </section>
        ))}
      </div>
    </div>
  );
};
