import React, { useCallback, useEffect, useState } from 'react';
import { Flame, Radio, RefreshCw, Zap } from 'lucide-react';
import { fetchNowcastOverview } from '../services/api';
import { LoadingSkeleton } from '../components/LoadingSkeleton';
import { ErrorState } from '../components/ErrorState';

export const NowcastPage: React.FC = () => {
  const [data, setData] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await fetchNowcastOverview());
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load Nowcasting');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  if (loading && !data) return <LoadingSkeleton />;
  if (error && !data) return <ErrorState title="Nowcasting Unavailable" message={error} onRetry={() => void loadData()} />;
  if (!data) return null;

  const radar = (data.imd_radar as Record<string, unknown>) ?? {};
  const lightning = (data.imd_lightning as Record<string, unknown>) ?? {};
  const firms = (data.nasa_firms as Record<string, unknown>) ?? {};

  return (
    <div className="space-y-5">
      <section className="mv-glass rounded-xl p-4 sm:p-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <Radio className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
            <h2 className="font-display text-base font-semibold text-[#DCE4DF]">
              Weather Nowcasting &amp; Satellite Hazard Monitoring
            </h2>
          </div>
          <p className="mt-1 text-xs text-[#AAB6AF]">
            Integrates IMD Radar imagery, IMD Lightning detections, District Nowcasts, and NASA FIRMS VIIRS thermal hotspots.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void loadData()}
          className="inline-flex min-h-[34px] items-center gap-1.5 rounded-lg border border-[rgba(220,228,223,0.18)] bg-[#0D1210] px-3 py-1.5 text-xs font-medium text-[#DCE4DF]"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          Refresh Nowcast
        </button>
      </section>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <section className="mv-glass rounded-xl p-4 space-y-2">
          <h3 className="font-display text-sm font-semibold text-[#DCE4DF] flex items-center gap-1.5">
            <Radio className="h-4 w-4 text-sky-300" aria-hidden="true" />
            IMD Radar Imagery
          </h3>
          <span data-testid="nowcast-radar-badge" className="inline-block rounded-full border border-amber-400/40 bg-amber-500/15 px-2 py-0.5 text-[10px] text-amber-200">
            {String(radar.status)}
          </span>
          <p className="text-xs text-[#AAB6AF]">{String(radar.note)}</p>
        </section>

        <section className="mv-glass rounded-xl p-4 space-y-2">
          <h3 className="font-display text-sm font-semibold text-[#DCE4DF] flex items-center gap-1.5">
            <Zap className="h-4 w-4 text-yellow-300" aria-hidden="true" />
            IMD Lightning &amp; District Nowcast
          </h3>
          <span className="inline-block rounded-full border border-amber-400/40 bg-amber-500/15 px-2 py-0.5 text-[10px] text-amber-200">
            {String(lightning.status)}
          </span>
          <p className="text-xs text-[#AAB6AF]">{String(lightning.note)}</p>
        </section>

        <section className="mv-glass rounded-xl p-4 space-y-2">
          <h3 className="font-display text-sm font-semibold text-[#DCE4DF] flex items-center gap-1.5">
            <Flame className="h-4 w-4 text-orange-400" aria-hidden="true" />
            NASA FIRMS VIIRS Hotspots
          </h3>
          <span className="inline-block rounded-full border border-amber-400/40 bg-amber-500/15 px-2 py-0.5 text-[10px] text-amber-200">
            {String(firms.status)}
          </span>
          <p className="text-xs text-[#AAB6AF]">{String(firms.note)}</p>
        </section>
      </div>
    </div>
  );
};
