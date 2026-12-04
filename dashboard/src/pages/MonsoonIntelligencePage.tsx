import React, { useCallback, useEffect, useState } from 'react';
import {
  Compass,
  Droplets,
  Info,
  RefreshCw,
  ShieldAlert,
  Wind,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  fetchMonsoonEvidencePackage,
  fetchMonsoonOverview,
} from '../services/api';
import type {
  MonsoonOverviewResponse,
  ScientificClassification,
  ScientificEvidencePackage,
} from '../types/climate';
import { LoadingSkeleton } from '../components/LoadingSkeleton';
import { ErrorState } from '../components/ErrorState';

interface MonsoonIntelligencePageProps {
  selectedLocationKey: string;
  onChangeLocationKey: (key: string) => void;
}

const CLASSIFICATION_STYLES: Record<ScientificClassification, string> = {
  OFFICIAL_SOURCE: 'border-emerald-400/40 bg-emerald-500/15 text-emerald-200',
  OBSERVED: 'border-emerald-400/40 bg-emerald-500/15 text-emerald-200',
  MODEL_FORECAST: 'border-sky-400/40 bg-sky-500/15 text-sky-200',
  DERIVED_INDICATOR: 'border-[#C7F36B]/40 bg-[#C7F36B]/12 text-[#C7F36B]',
  HISTORICAL_ANALYSIS: 'border-indigo-400/40 bg-indigo-500/15 text-indigo-200',
  EXPERIMENTAL_RISK: 'border-amber-400/40 bg-amber-500/15 text-amber-200',
  INSUFFICIENT_DATA: 'border-amber-400/40 bg-amber-500/15 text-amber-200',
};

export const MonsoonIntelligencePage: React.FC<MonsoonIntelligencePageProps> = ({
  selectedLocationKey,
}) => {
  const [data, setData] = useState<MonsoonOverviewResponse | null>(null);
  const [evidence, setEvidence] = useState<ScientificEvidencePackage | null>(null);
  const [selectedRegionKey, setSelectedRegionKey] = useState<string>('west_coast');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async (locKey: string, regKey: string) => {
    setLoading(true);
    setError(null);
    try {
      const [overview, pkg] = await Promise.all([
        fetchMonsoonOverview(locKey),
        fetchMonsoonEvidencePackage(regKey),
      ]);
      setData(overview);
      setEvidence(pkg);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load Monsoon Intelligence data');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData(selectedLocationKey, selectedRegionKey);
  }, [selectedLocationKey, selectedRegionKey, loadData]);

  if (loading && !data) {
    return <LoadingSkeleton />;
  }

  if (error && !data) {
    return (
      <ErrorState
        title="Monsoon Intelligence Unavailable"
        message={error}
        onRetry={() => void loadData(selectedLocationKey, selectedRegionKey)}
      />
    );
  }

  if (!data) return null;

  const regionalChartData = data.rainfall_distribution.regions.map((r) => ({
    region: r.region_name,
    mm: r.area_weighted_mm ?? 0,
    coverage: 100 - r.missing_coverage_pct,
  }));

  return (
    <div className="space-y-5">
      {/* Header */}
      <section className="mv-glass rounded-xl p-4 sm:p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <Compass className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
              <h2 className="font-display text-base font-semibold text-[#DCE4DF]">
                Monsoon Intelligence — India Southwest Monsoon & Circulation
              </h2>
              <span className="rounded-full border border-[#C7F36B]/35 bg-[#C7F36B]/10 px-2.5 py-0.5 text-[10px] font-medium text-[#C7F36B]">
                LIVE_POINT_FORECAST · Official vs. Derived Separation
              </span>
            </div>
            <p className="mt-1 text-xs text-[#AAB6AF]">
              Tracks official IMD onset/withdrawal declarations, selected-city NWP forecast sample means,
              climatological anomaly gates, Rajeevan et al. (2010) July–August active/break spells, and surface moisture proxies.
            </p>
          </div>
          <button
            type="button"
            onClick={() => void loadData(selectedLocationKey, selectedRegionKey)}
            disabled={loading}
            className="inline-flex min-h-[34px] items-center gap-1.5 rounded-lg border border-[rgba(220,228,223,0.18)] bg-[#0D1210] px-3 py-1.5 text-xs font-medium text-[#DCE4DF] hover:border-[#C7F36B]/40 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} aria-hidden="true" />
            Refresh Monsoon Data
          </button>
        </div>
      </section>

      {/* Official Onset & Withdrawal */}
      <section className="mv-glass rounded-xl p-4 sm:p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="font-display text-sm font-semibold text-[#DCE4DF]">
            Official Monsoon Onset & Withdrawal Declarations
          </h3>
          <span
            data-testid="monsoon-imd-status-badge"
            className={`rounded-full border px-2.5 py-0.5 text-[10px] font-semibold ${
              data.onset_withdrawal.imd_configured
                ? CLASSIFICATION_STYLES.OFFICIAL_SOURCE
                : CLASSIFICATION_STYLES.INSUFFICIENT_DATA
            }`}
          >
            {data.onset_withdrawal.imd_configured ? 'OFFICIAL_SOURCE (IMD Live)' : 'IMD NOT_CONFIGURED'}
          </span>
        </div>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {data.onset_withdrawal.bulletins.map((b) => (
            <div
              key={b.bulletin_id}
              className="rounded-lg border border-[rgba(220,228,223,0.12)] bg-[#080B0A]/80 p-3 space-y-1.5"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold uppercase tracking-wide text-[#DCE4DF]">
                  {b.bulletin_type} · {b.region_name}
                </span>
                <span className={`rounded-full border px-2 py-0.5 text-[10px] ${CLASSIFICATION_STYLES[b.classification]}`}>
                  {b.declaration_status}
                </span>
              </div>
              <p className="text-xs text-[#AAB6AF]">{b.uncertainty_note ?? b.methodology}</p>
              <p className="text-[11px] text-[#7D8A82]">Source: {b.source_name}</p>
            </div>
          ))}
        </div>
        <p className="text-[11px] text-[#AAB6AF] flex items-start gap-1.5">
          <Info className="h-3.5 w-3.5 shrink-0 text-[#C7F36B] mt-0.5" aria-hidden="true" />
          <span>{data.onset_withdrawal.scientific_note}</span>
        </p>
      </section>

      {/* Selected-City Forecast Rainfall Sample */}
      <section className="mv-glass rounded-xl p-4 sm:p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="font-display text-sm font-semibold text-[#DCE4DF]">
              Selected-City Forecast Sample Mean (Point Forecast — Not Complete Gridded Coverage)
            </h3>
            <p className="text-xs text-[#AAB6AF]">
              All-India City Sample Mean: {data.rainfall_distribution.national.area_weighted_mm ?? '—'} mm ·{' '}
              {data.rainfall_distribution.national.valid_samples}/
              {data.rainfall_distribution.national.expected_samples} cities ·{' '}
              {data.rainfall_distribution.national.classification}
            </p>
          </div>
          <span className="rounded-full border border-sky-400/40 bg-sky-500/15 px-2.5 py-0.5 text-[10px] font-medium text-sky-200">
            SELECTED_CITY_SAMPLE_MEAN · 5-Day NWP
          </span>
        </div>

        <div className="h-56 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={regionalChartData} margin={{ top: 8, right: 16, left: 0, bottom: 8 }}>
              <CartesianGrid stroke="rgba(220,228,223,0.1)" strokeDasharray="3 3" />
              <XAxis dataKey="region" tick={{ fill: '#AAB6AF', fontSize: 10 }} />
              <YAxis tick={{ fill: '#AAB6AF', fontSize: 11 }} unit=" mm" />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#0D1210',
                  borderColor: 'rgba(220,228,223,0.2)',
                  color: '#DCE4DF',
                  fontSize: '12px',
                }}
              />
              <Bar dataKey="mm" name="Area-Weighted Forecast (mm)" fill="#38BDF8" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="overflow-x-auto rounded-lg border border-[rgba(220,228,223,0.12)]">
          <table className="w-full text-left text-xs text-[#DCE4DF]">
            <thead className="bg-[#080B0A] text-[10px] uppercase tracking-wider text-[#AAB6AF]">
              <tr>
                <th className="px-3 py-2">Region</th>
                <th className="px-3 py-2">City Sample Mean (mm)</th>
                <th className="px-3 py-2">Cities</th>
                <th className="px-3 py-2">Missing City %</th>
                <th className="px-3 py-2">Classification</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[rgba(220,228,223,0.08)] font-mono tabular-nums">
              {data.rainfall_distribution.regions.map((r) => (
                <tr key={r.region_key}>
                  <td className="px-3 py-2 font-sans font-medium">{r.region_name}</td>
                  <td className="px-3 py-2">{r.area_weighted_mm !== null ? r.area_weighted_mm.toFixed(2) : '—'}</td>
                  <td className="px-3 py-2">
                    {r.valid_samples}/{r.expected_samples}
                  </td>
                  <td className="px-3 py-2">{r.missing_coverage_pct}%</td>
                  <td className="px-3 py-2">
                    <span className={`rounded-full border px-2 py-0.5 text-[10px] ${CLASSIFICATION_STYLES[r.classification]}`}>
                      {r.classification}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Anomalies & Active/Break Gates */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <section className="mv-glass rounded-xl p-4 sm:p-5 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h3 className="font-display text-sm font-semibold text-[#DCE4DF] flex items-center gap-1.5">
              <Droplets className="h-4 w-4 text-sky-300" aria-hidden="true" />
              Climatological Rainfall Anomalies
            </h3>
            <span className={`rounded-full border px-2.5 py-0.5 text-[10px] ${CLASSIFICATION_STYLES.INSUFFICIENT_DATA}`}>
              {data.rainfall_anomalies.status}
            </span>
          </div>
          <p className="text-xs text-[#AAB6AF]">{data.rainfall_anomalies.reason}</p>
        </section>

        <section className="mv-glass rounded-xl p-4 sm:p-5 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h3 className="font-display text-sm font-semibold text-[#DCE4DF] flex items-center gap-1.5">
              <ShieldAlert className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
              Active / Break Monsoon Spell Research
            </h3>
            <span
              data-testid="active-break-status-badge"
              className={`rounded-full border px-2.5 py-0.5 text-[10px] ${CLASSIFICATION_STYLES[data.active_break.classification]}`}
            >
              {data.active_break.status}
            </span>
          </div>
          <p className="text-xs text-[#DCE4DF]">{data.active_break.meteorological_definition}</p>
          <p className="text-[11px] text-[#AAB6AF]">
            Thresholds: {data.active_break.thresholds} ({data.active_break.persistence_requirement})
          </p>
          {data.active_break.reason && (
            <p className="text-[11px] text-amber-200">{data.active_break.reason}</p>
          )}
        </section>
      </div>

      {/* Moisture & Circulation */}
      <section className="mv-glass rounded-xl p-4 sm:p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="font-display text-sm font-semibold text-[#DCE4DF] flex items-center gap-1.5">
            <Wind className="h-4 w-4 text-cyan-300" aria-hidden="true" />
            Moisture Transport & Atmospheric Circulation ({data.moisture_circulation.location_key})
          </h3>
          <span
            className={`rounded-full border px-2.5 py-0.5 text-[10px] ${
              CLASSIFICATION_STYLES[data.moisture_circulation.ivt.classification]
            }`}
          >
            IVT: {data.moisture_circulation.ivt.classification}
          </span>
        </div>
        <div className="rounded-lg border border-amber-400/25 bg-amber-500/5 p-3 text-xs text-amber-200">
          <strong>{data.moisture_circulation.ivt.indicator_name}:</strong>{' '}
          {data.moisture_circulation.ivt.reason}
        </div>
        {data.moisture_circulation.surface_indicators.length > 0 && (
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            {data.moisture_circulation.surface_indicators.map((ind) => (
              <div
                key={ind.indicator_id}
                className="rounded-lg border border-[rgba(220,228,223,0.12)] bg-[#080B0A]/80 p-3 space-y-1"
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-[#DCE4DF]">{ind.indicator_name}</span>
                  <span className="font-mono text-sm font-bold text-[#C7F36B]">
                    {ind.value} {ind.unit}
                  </span>
                </div>
                <p className="text-[11px] text-[#AAB6AF]">{ind.note}</p>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Structured AI Evidence Package */}
      {evidence && (
        <section className="mv-glass rounded-xl p-4 sm:p-5 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="font-display text-sm font-semibold text-[#DCE4DF]">
              Structured Scientific Evidence Package (AI-Ready)
            </h3>
            <select
              aria-label="Evidence Region"
              value={selectedRegionKey}
              onChange={(e) => setSelectedRegionKey(e.target.value)}
              className="rounded-lg border border-[rgba(220,228,223,0.18)] bg-[#080B0A] px-2.5 py-1 text-xs text-[#DCE4DF]"
            >
              {data.rainfall_distribution.regions.map((r) => (
                <option key={r.region_key} value={r.region_key}>
                  {r.region_name}
                </option>
              ))}
            </select>
          </div>
          <p className="text-xs text-[#AAB6AF]">{evidence.uncertainty_assessment}</p>
          <ul className="list-disc pl-5 text-xs text-[#DCE4DF] space-y-1">
            {evidence.missing_data_disclosures.map((d, i) => (
              <li key={i}>{d}</li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
};
