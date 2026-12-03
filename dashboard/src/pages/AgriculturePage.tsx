import React, { useCallback, useEffect, useState } from 'react';
import { RefreshCw, Sprout } from 'lucide-react';
import { fetchAgricultureOverview } from '../services/api';
import type { AgricultureOverviewResponse } from '../types/climate';
import { LoadingSkeleton } from '../components/LoadingSkeleton';
import { ErrorState } from '../components/ErrorState';

interface AgriculturePageProps {
  selectedLocationKey: string;
}

export const AgriculturePage: React.FC<AgriculturePageProps> = ({ selectedLocationKey }) => {
  const [cropId, setCropId] = useState<string>('wheat_rabi');
  const [sowingDate, setSowingDate] = useState<string>('');
  const [data, setData] = useState<AgricultureOverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async (locKey: string, cId: string, sow: string) => {
    setLoading(true);
    setError(null);
    try {
      setData(
        await fetchAgricultureOverview({
          locationKey: locKey,
          cropId: cId,
          sowingDate: sow || undefined,
        }),
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load Agricultural Intelligence');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData(selectedLocationKey, cropId, sowingDate);
  }, [selectedLocationKey, cropId, sowingDate, loadData]);

  if (loading && !data) return <LoadingSkeleton />;
  if (error && !data) return <ErrorState title="Agriculture Unavailable" message={error} onRetry={() => void loadData(selectedLocationKey, cropId, sowingDate)} />;
  if (!data) return null;

  return (
    <div className="space-y-5">
      <section className="mv-glass rounded-xl p-4 sm:p-5 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <Sprout className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
              <h2 className="font-display text-base font-semibold text-[#DCE4DF]">
                Agricultural Climate Intelligence &amp; FAO-56 Irrigation Support
              </h2>
              <span
                data-testid="agri-stage-badge"
                className="rounded-full border border-[#C7F36B]/35 bg-[#C7F36B]/10 px-2.5 py-0.5 text-[10px] font-medium text-[#C7F36B]"
              >
                {data.crop_stage.status}
              </span>
            </div>
            <p className="mt-1 text-xs text-[#AAB6AF]">
              Integrates ICAR-CRIDA crop calendars, farmer-supplied sowing dates, official IMD Agromet gates, and FAO-56 ET0/ETc water balance.
            </p>
          </div>
          <button
            type="button"
            onClick={() => void loadData(selectedLocationKey, cropId, sowingDate)}
            disabled={loading}
            className="inline-flex min-h-[34px] items-center gap-1.5 rounded-lg border border-[rgba(220,228,223,0.18)] bg-[#0D1210] px-3 py-1.5 text-xs font-medium text-[#DCE4DF] hover:border-[#C7F36B]/40 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} aria-hidden="true" />
            Refresh Agriculture
          </button>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label htmlFor="agri-crop-select" className="block text-[11px] font-medium text-[#AAB6AF]">
              Reference Crop (ICAR-CRIDA / FAO-56)
            </label>
            <select
              id="agri-crop-select"
              value={cropId}
              onChange={(e) => setCropId(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[rgba(220,228,223,0.18)] bg-[#080B0A] px-3 py-2 text-xs text-[#DCE4DF]"
            >
              {data.crop_catalogue.map((c) => (
                <option key={c.crop_id} value={c.crop_id}>
                  {c.crop_name} ({c.season} · {c.sowing_window})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="agri-sowing-date" className="block text-[11px] font-medium text-[#AAB6AF]">
              Optional Farmer Sowing Date (required for stage &amp; Kc)
            </label>
            <input
              id="agri-sowing-date"
              type="date"
              value={sowingDate}
              onChange={(e) => setSowingDate(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[rgba(220,228,223,0.18)] bg-[#080B0A] px-3 py-2 text-xs text-[#DCE4DF]"
            />
          </div>
        </div>
      </section>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <section className="mv-glass rounded-xl p-4 sm:p-5 space-y-2">
          <h3 className="font-display text-sm font-semibold text-[#DCE4DF]">
            Official IMD Agromet Advisories
          </h3>
          <span className="inline-block rounded-full border border-amber-400/40 bg-amber-500/15 px-2 py-0.5 text-[10px] text-amber-200">
            {data.agromet_advisories.imd_configured ? 'IMD LIVE' : 'IMD NOT_CONFIGURED'}
          </span>
          <p className="text-xs text-[#AAB6AF]">{data.agromet_advisories.status_message}</p>
        </section>

        <section className="mv-glass rounded-xl p-4 sm:p-5 space-y-2">
          <h3 className="font-display text-sm font-semibold text-[#DCE4DF]">
            FAO-56 Reference ET0 &amp; Irrigation Water Balance
          </h3>
          <p className="text-xs text-[#AAB6AF]">Method: {data.irrigation.et0_method}</p>
          <div className="grid grid-cols-2 gap-2 text-xs font-mono">
            <div className="rounded bg-[#080B0A]/80 p-2">
              <div className="text-[10px] text-[#AAB6AF]">ET0 (mm/day)</div>
              <div className="text-sm font-bold text-[#DCE4DF]">{data.irrigation.et0_mm_day ?? '—'}</div>
            </div>
            <div className="rounded bg-[#080B0A]/80 p-2">
              <div className="text-[10px] text-[#AAB6AF]">ETc 5d (mm)</div>
              <div className="text-sm font-bold text-[#C7F36B]">{data.irrigation.etc_horizon_mm ?? '—'}</div>
            </div>
          </div>
          <p className="text-[11px] text-amber-200">{data.irrigation.advisory_note}</p>
        </section>
      </div>
    </div>
  );
};
