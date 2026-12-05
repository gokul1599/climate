import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Activity,
  AlertCircle,
  Archive,
  CheckCircle2,
  GitCompare,
  Info,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  fetchForecastArchiveOverview,
  fetchOperationsHealth,
  fetchTrustComparison,
  fetchVerificationBacktest,
  fetchVerificationModelComparison,
  fetchVerificationReport,
  fetchVerificationSummary,
  fetchWeatherArchiveRuns,
  fetchWeatherLocations,
  fetchWeatherProviders,
  triggerForecastArchiveIngest,
} from '../services/api';
import {
  ForecastArchiveRun,
  ProviderStatusItem,
  TrustComparisonResponse,
  VerificationMetricReport,
  WeatherLocationOption,
} from '../types/climate';
import { ErrorState } from '../components/ErrorState';
import { LoadingSkeleton } from '../components/LoadingSkeleton';
import { EmptyState } from '../components/EmptyState';

interface ForecastTrustCenterPageProps {
  selectedLocationKey: string;
  onChangeLocationKey: (key: string) => void;
}

const COMPARE_VARIABLES: { key: 't2m' | 'tp' | 'rh' | 'wind_speed' | 'msl' | 'tcc'; label: string }[] = [
  { key: 't2m', label: '2m Temperature (°C)' },
  { key: 'tp', label: 'Precipitation Rate (mm/h)' },
  { key: 'wind_speed', label: '10m Wind Speed (m/s)' },
  { key: 'rh', label: 'Relative Humidity (%)' },
  { key: 'msl', label: 'Mean Sea Level Pressure (hPa)' },
  { key: 'tcc', label: 'Total Cloud Cover (%)' },
];

const MODEL_COLORS = ['#C7F36B', '#60A5FA', '#FCD34D', '#F472B6', '#34D399'];

function formatStatWithUnit(value: number | null | undefined, unit?: string | null): string {
  if (typeof value !== 'number' || !Number.isFinite(value)) {
    return '—';
  }
  const cleanUnit = (unit ?? '').trim();
  return cleanUnit ? `${value} ${cleanUnit}` : String(value);
}

function healthBadgeStyle(state: ProviderStatusItem['state']): string {
  switch (state) {
    case 'healthy':
      return 'border-emerald-400/40 bg-emerald-500/15 text-emerald-300';
    case 'degraded':
    case 'stale':
      return 'border-amber-400/40 bg-amber-500/15 text-amber-200';
    case 'unavailable':
      return 'border-rose-400/40 bg-rose-500/15 text-rose-300';
    default:
      return 'border-[rgba(220,228,223,0.2)] bg-[#080B0A] text-[#AAB6AF]';
  }
}

export const ForecastTrustCenterPage: React.FC<ForecastTrustCenterPageProps> = ({
  selectedLocationKey,
  onChangeLocationKey,
}) => {
  const [locations, setLocations] = useState<WeatherLocationOption[]>([]);
  const [variable, setVariable] = useState<'t2m' | 'tp' | 'rh' | 'wind_speed' | 'msl' | 'tcc'>('t2m');

  const [comparison, setComparison] = useState<TrustComparisonResponse | null>(null);
  const [verification, setVerification] = useState<VerificationMetricReport | null>(null);
  const [providers, setProviders] = useState<ProviderStatusItem[]>([]);
  const [runs, setRuns] = useState<ForecastArchiveRun[]>([]);
  const [p7Summary, setP7Summary] = useState<Record<string, unknown> | null>(null);
  const [p7Backtest, setP7Backtest] = useState<Record<string, unknown> | null>(null);
  const [p8Archive, setP8Archive] = useState<{
    runs: Record<string, unknown>[];
    jobs: Record<string, unknown>[];
    coverage: Record<string, unknown>[];
  } | null>(null);
  const [p8ModelCmp, setP8ModelCmp] = useState<Record<string, unknown>[] | null>(null);
  const [archivingProvider, setArchivingProvider] = useState<string | null>(null);
  const [p9Ops, setP9Ops] = useState<{
    workers: Record<string, unknown>[];
    observation_coverage: Record<string, unknown>[];
    observation_revision_count: number;
    storage: Record<string, unknown>;
    eccodes_host: Record<string, unknown>;
  } | null>(null);
  const [s21Comparison, setS21Comparison] = useState<Record<string, unknown> | null>(null);
  const [s21Verification, setS21Verification] = useState<Record<string, unknown> | null>(null);
  const [s21Research, setS21Research] = useState<Record<string, unknown> | null>(null);
  const [s21dSummaries, setS21dSummaries] = useState<Record<string, unknown> | null>(null);
  const [s21dProbVerif, setS21dProbVerif] = useState<Record<string, unknown> | null>(null);
  const [sixPopReadiness, setSixPopReadiness] = useState<Record<string, unknown>[] | null>(null);
  const [sixPopMeta, setSixPopMeta] = useState<Record<string, unknown> | null>(null);

  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    fetchWeatherLocations()
      .then((list) => {
        if (active) setLocations(list);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  const loadTrustData = useCallback(async (locKey: string, varKey: typeof variable) => {
    setLoading(true);
    setError(null);
    try {
      const [cmpRes, verRes, provRes, runsRes, sumRes, btRes, archRes, mcmpRes, opsRes, s21Cmp, s21Ver, s21Res, s21dSum, s21dVer, sixPop] =
        await Promise.all([
        fetchTrustComparison({ locationKey: locKey, variable: varKey }),
        fetchVerificationReport({ locationKey: locKey, variable: varKey }),
        fetchWeatherProviders(),
        fetchWeatherArchiveRuns(20),
        typeof fetchVerificationSummary === 'function'
          ? fetchVerificationSummary({ locationKey: locKey, variable: varKey === 'tp' ? 'tp' : 't2m_max' }).catch(() => null)
          : Promise.resolve(null),
        typeof fetchVerificationBacktest === 'function'
          ? fetchVerificationBacktest().catch(() => null)
          : Promise.resolve(null),
        typeof fetchForecastArchiveOverview === 'function'
          ? fetchForecastArchiveOverview().catch(() => null)
          : Promise.resolve(null),
        typeof fetchVerificationModelComparison === 'function'
          ? fetchVerificationModelComparison({
              locationKey: locKey,
              variable: varKey === 'tp' ? 'tp' : varKey === 'wind_speed' ? 'wind_speed' : varKey === 't2m' ? 't2m' : 't2m_max',
              leadHours: varKey === 't2m' || varKey === 'wind_speed' ? -1 : 24,
            }).catch(() => null)
          : Promise.resolve(null),
        typeof fetchOperationsHealth === 'function'
          ? fetchOperationsHealth().catch(() => null)
          : Promise.resolve(null),
        typeof fetch === 'function'
          ? fetch(`/api/forecast-intelligence/comparison?location_key=${encodeURIComponent(locKey)}&variable=${varKey === 'tp' ? 'tp' : 't2m'}`)
              .then((r) => (r.ok ? r.json() : null))
              .catch(() => null)
          : Promise.resolve(null),
        typeof fetch === 'function'
          ? fetch(`/api/forecast-intelligence/verification?location_key=${encodeURIComponent(locKey)}&variable=${varKey === 'tp' ? 'tp' : 't2m'}`)
              .then((r) => (r.ok ? r.json() : null))
              .catch(() => null)
          : Promise.resolve(null),
        typeof fetch === 'function'
          ? fetch('/api/forecast-intelligence/research-readiness')
              .then((r) => (r.ok ? r.json() : null))
              .catch(() => null)
          : Promise.resolve(null),
        typeof fetch === 'function'
          ? fetch(`/api/forecast-intelligence/ensemble/summaries?location_key=${encodeURIComponent(locKey)}&variable=${varKey === 'tp' ? 'tp' : 't2m'}`)
              .then((r) => (r.ok ? r.json() : null))
              .catch(() => null)
          : Promise.resolve(null),
        typeof fetch === 'function'
          ? fetch(`/api/forecast-intelligence/ensemble/verification?location_key=${encodeURIComponent(locKey)}&variable=${varKey === 'tp' ? 'tp' : 't2m'}`)
              .then((r) => (r.ok ? r.json() : null))
              .catch(() => null)
          : Promise.resolve(null),
        typeof fetch === 'function'
          ? fetch('/api/forecast-intelligence/verification-readiness')
              .then((r) => (r.ok ? r.json() : null))
              .catch(() => null)
          : Promise.resolve(null),
      ]);
      setComparison(cmpRes);
      setVerification(verRes);
      setProviders(provRes);
      setRuns(runsRes);
      if (sumRes) setP7Summary(sumRes);
      if (btRes) setP7Backtest(btRes);
      if (archRes) setP8Archive(archRes);
      if (mcmpRes) setP8ModelCmp(mcmpRes.models ?? []);
      if (opsRes) setP9Ops(opsRes);
      if (s21Cmp) setS21Comparison(s21Cmp as unknown as Record<string, unknown>);
      if (s21Ver) setS21Verification(s21Ver);
      if (s21Res) setS21Research(s21Res);
      if (s21dSum) setS21dSummaries(s21dSum);
      if (s21dVer) setS21dProbVerif(s21dVer);
      if (sixPop && Array.isArray(sixPop.populations)) {
        setSixPopReadiness(sixPop.populations as Record<string, unknown>[]);
        setSixPopMeta(sixPop as Record<string, unknown>);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load Forecast Trust Center data');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadTrustData(selectedLocationKey, variable);
  }, [selectedLocationKey, variable, loadTrustData]);

  const multiModelChartData = useMemo(() => {
    if (!comparison?.series) return [];
    const formatValidLabel = (validUtc: string) => {
      const dt = new Date(validUtc);
      return Number.isNaN(dt.getTime())
        ? validUtc
        : new Intl.DateTimeFormat('en-IN', {
            timeZone: 'Asia/Kolkata',
            day: '2-digit',
            month: 'short',
            hour: '2-digit',
            minute: '2-digit',
            hour12: false,
          }).format(dt);
    };

    const byValid = new Map<string, Record<string, string | number>>();
    if (Array.isArray(comparison.series)) {
      for (const item of comparison.series) {
        const row: Record<string, string | number> =
          byValid.get(item.valid_time_utc) ?? {
            validUtc: item.valid_time_utc,
            label: formatValidLabel(item.valid_time_utc),
          };
        for (const [modelKey, val] of Object.entries(item.values_by_model ?? {})) {
          if (typeof val === 'number') {
            row[modelKey] = val;
          }
        }
        byValid.set(item.valid_time_utc, row);
      }
    } else {
      for (const [modelKey, points] of Object.entries(comparison.series)) {
        if (!Array.isArray(points)) continue;
        for (const pt of points) {
          const row =
            byValid.get(pt.valid_time_utc) ?? {
              validUtc: pt.valid_time_utc,
              label: formatValidLabel(pt.valid_time_utc),
            };
          row[modelKey] = pt.value;
          byValid.set(pt.valid_time_utc, row);
        }
      }
    }
    return Array.from(byValid.values()).sort((a, b) =>
      String(a.validUtc).localeCompare(String(b.validUtc)),
    );
  }, [comparison]);

  return (
    <div className="space-y-5">
      {/* Header & Selector */}
      <section className="mv-glass rounded-xl p-4 sm:p-5 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
              <h2 className="font-display text-base font-semibold text-[#DCE4DF]">
                Forecast Trust Center — Multi-Model & Verification Transparency
              </h2>
              <span className="rounded-full border border-[#C7F36B]/35 bg-[#C7F36B]/10 px-2.5 py-0.5 text-[10px] font-medium text-[#C7F36B]">
                No Synthetic Accuracy · Deterministic Spread Disclosure
              </span>
            </div>
            <p className="mt-1 text-xs text-[#AAB6AF]">
              Inspect compatible multi-model agreement, archived forecast cycles, provider licensing
              & availability, and strict observation-backed verification adequacy.
            </p>
          </div>
          <button
            type="button"
            onClick={() => void loadTrustData(selectedLocationKey, variable)}
            disabled={loading}
            className="inline-flex min-h-[34px] items-center gap-1.5 rounded-lg border border-[rgba(220,228,223,0.18)] bg-[#0D1210] px-3 py-1.5 text-xs font-medium text-[#DCE4DF] hover:border-[#C7F36B]/40 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} aria-hidden="true" />
            Refresh Trust Data
          </button>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label htmlFor="trust-location-select" className="block text-[11px] font-medium text-[#AAB6AF]">
              Location
            </label>
            <select
              id="trust-location-select"
              value={selectedLocationKey}
              onChange={(e) => onChangeLocationKey(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[rgba(220,228,223,0.18)] bg-[#080B0A] px-3 py-2 text-xs text-[#DCE4DF]"
            >
              {locations.length > 0 ? (
                locations.map((loc) => (
                  <option key={loc.location_key} value={loc.location_key}>
                    {loc.canonical_name}, {loc.state}
                  </option>
                ))
              ) : (
                <option value={selectedLocationKey}>{selectedLocationKey}</option>
              )}
            </select>
          </div>

          <div>
            <label htmlFor="trust-variable-select" className="block text-[11px] font-medium text-[#AAB6AF]">
              Compared Variable
            </label>
            <select
              id="trust-variable-select"
              value={variable}
              onChange={(e) => setVariable(e.target.value as typeof variable)}
              className="mt-1 w-full rounded-lg border border-[rgba(220,228,223,0.18)] bg-[#080B0A] px-3 py-2 text-xs text-[#DCE4DF]"
            >
              {COMPARE_VARIABLES.map((v) => (
                <option key={v.key} value={v.key}>
                  {v.label}
                </option>
              ))}
            </select>
          </div>
        </div>
      </section>

      {error && (
        <ErrorState
          title="Forecast Trust Center Unavailable"
          message={error}
          onRetry={() => void loadTrustData(selectedLocationKey, variable)}
        />
      )}

      {loading && !comparison && <LoadingSkeleton lines={6} />}

      {/* Multi-Model Comparison & Deterministic Spread */}
      {comparison && (
        <section aria-labelledby="trust-compare-heading" className="mv-glass rounded-xl p-4 sm:p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <GitCompare className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
              <h3 id="trust-compare-heading" className="font-display text-sm font-semibold text-[#DCE4DF]">
                Multi-Model Forecast Comparison ({comparison.models_compared.length} compatible{' '}
                {comparison.models_compared.length === 1 ? 'model' : 'models'})
              </h3>
            </div>
            {comparison.unit && (
              <span className="font-mono text-[11px] text-[#AAB6AF]">Unit: {comparison.unit}</span>
            )}
          </div>

          <div
            role="note"
            className="flex items-start gap-2 rounded-lg border border-amber-400/30 bg-amber-500/10 p-3 text-xs text-amber-100"
          >
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-amber-300" aria-hidden="true" />
            <div>
              <span className="font-semibold">Scientific Note:</span> {comparison.scientific_note}
            </div>
          </div>

          {multiModelChartData.length > 0 ? (
            <div className="h-64 w-full rounded-lg border border-[rgba(220,228,223,0.12)] bg-[#080B0A]/70 p-3">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={multiModelChartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(220,228,223,0.1)" />
                  <XAxis dataKey="label" stroke="#AAB6AF" fontSize={10} />
                  <YAxis stroke="#AAB6AF" fontSize={10} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#111815',
                      borderColor: 'rgba(220,228,223,0.2)',
                      color: '#DCE4DF',
                      fontSize: 11,
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  {comparison.models_compared.map((modelKey, idx) => (
                    <Line
                      key={modelKey}
                      type="monotone"
                      dataKey={modelKey}
                      stroke={MODEL_COLORS[idx % MODEL_COLORS.length]}
                      strokeWidth={2}
                      dot={{ r: 3 }}
                    />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <EmptyState
              title="No Compatible Series Loaded"
              description="No archived or live forecast runs contain this variable at the selected location yet."
            />
          )}

          {comparison.spread.length > 0 && (
            <div className="overflow-x-auto rounded-lg border border-[rgba(220,228,223,0.12)]">
              <table className="w-full text-left text-xs text-[#DCE4DF]">
                <thead className="bg-[#080B0A] text-[10px] uppercase tracking-wider text-[#AAB6AF]">
                  <tr>
                    <th className="px-3 py-2">Valid UTC</th>
                    <th className="px-3 py-2">Models Compared</th>
                    <th className="px-3 py-2">Min</th>
                    <th className="px-3 py-2">Mean</th>
                    <th className="px-3 py-2">Max</th>
                    <th className="px-3 py-2">Deterministic Spread</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[rgba(220,228,223,0.08)] font-mono tabular-nums">
                  {comparison.spread.map((sp) => (
                    <tr key={sp.valid_time_utc}>
                      <td className="px-3 py-2">{sp.valid_time_utc}</td>
                      <td className="px-3 py-2">{sp.model_count}</td>
                      <td className="px-3 py-2">
                        {formatStatWithUnit(sp.min_value ?? sp.model_min, sp.unit)}
                      </td>
                      <td className="px-3 py-2">
                        {formatStatWithUnit(sp.mean_value ?? sp.model_mean, sp.unit)}
                      </td>
                      <td className="px-3 py-2">
                        {formatStatWithUnit(sp.max_value ?? sp.model_max, sp.unit)}
                      </td>
                      <td className="px-3 py-2 text-[#C7F36B]">
                        {formatStatWithUnit(sp.spread_range, sp.unit)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {comparison.rejected_incompatible.length > 0 && (
            <div className="rounded-lg border border-rose-400/30 bg-rose-950/20 p-3 text-xs text-rose-200">
              <div className="font-semibold">Rejected Incompatible Series (Temporal/Unit Mismatch)</div>
              <ul className="mt-1 list-disc pl-4">
                {comparison.rejected_incompatible.map((rej, i) => (
                  <li key={`${rej.model_id}-${i}`}>
                    <span className="font-mono">{rej.provider_id}/{rej.model_id}</span>: {rej.reason}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>
      )}

      {/* Observation Verification Panel (Honest INSUFFICIENT_VERIFICATION_DATA Gate) */}
      {verification && (
        <section aria-labelledby="trust-verify-heading" className="mv-glass rounded-xl p-4 sm:p-5 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              {verification.status === 'VERIFIED' ? (
                <CheckCircle2 className="h-4 w-4 text-emerald-300" aria-hidden="true" />
              ) : (
                <ShieldAlert className="h-4 w-4 text-amber-300" aria-hidden="true" />
              )}
              <h3 id="trust-verify-heading" className="font-display text-sm font-semibold text-[#DCE4DF]">
                Observation-Backed Forecast Verification ({verification.model_id})
              </h3>
            </div>
            <span
              data-testid="verification-status-badge"
              className={`rounded-full border px-2.5 py-0.5 font-mono text-[10px] font-semibold ${
                verification.status === 'VERIFIED'
                  ? 'border-emerald-400/40 bg-emerald-500/15 text-emerald-300'
                  : 'border-amber-400/40 bg-amber-500/15 text-amber-200'
              }`}
            >
              {verification.status}
            </span>
          </div>

          {verification.status === 'INSUFFICIENT_VERIFICATION_DATA' ? (
            <div className="rounded-lg border border-amber-400/30 bg-[#080B0A]/80 p-3.5 text-xs text-[#DCE4DF]">
              <div className="font-semibold text-amber-200">
                Verification Gate Active: Matched Pairs {verification.matched_samples} /{' '}
                {verification.min_required_samples} required
              </div>
              <p className="mt-1 text-[#AAB6AF]">{verification.reason}</p>
            </div>
          ) : (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7 font-mono text-xs">
              <div className="rounded-lg border border-[rgba(220,228,223,0.12)] bg-[#080B0A]/70 p-2.5">
                <div className="text-[10px] text-[#AAB6AF]">Matched Pairs</div>
                <div className="mt-1 text-base text-[#DCE4DF]">{verification.matched_samples}</div>
              </div>
              <div className="rounded-lg border border-[rgba(220,228,223,0.12)] bg-[#080B0A]/70 p-2.5">
                <div className="text-[10px] text-[#AAB6AF]">MAE</div>
                <div className="mt-1 text-base text-[#C7F36B]">{verification.mae ?? '—'}</div>
              </div>
              <div className="rounded-lg border border-[rgba(220,228,223,0.12)] bg-[#080B0A]/70 p-2.5">
                <div className="text-[10px] text-[#AAB6AF]">RMSE</div>
                <div className="mt-1 text-base text-[#DCE4DF]">{verification.rmse ?? '—'}</div>
              </div>
              <div className="rounded-lg border border-[rgba(220,228,223,0.12)] bg-[#080B0A]/70 p-2.5">
                <div className="text-[10px] text-[#AAB6AF]">Bias</div>
                <div className="mt-1 text-base text-[#DCE4DF]">{verification.bias ?? '—'}</div>
              </div>
              <div className="rounded-lg border border-[rgba(220,228,223,0.12)] bg-[#080B0A]/70 p-2.5">
                <div className="text-[10px] text-[#AAB6AF]">Corr</div>
                <div className="mt-1 text-base text-[#DCE4DF]">{verification.correlation ?? '—'}</div>
              </div>
              <div className="rounded-lg border border-[rgba(220,228,223,0.12)] bg-[#080B0A]/70 p-2.5">
                <div className="text-[10px] text-[#AAB6AF]">CSI</div>
                <div className="mt-1 text-base text-[#C7F36B]">{verification.csi ?? '—'}</div>
              </div>
              <div className="rounded-lg border border-[rgba(220,228,223,0.12)] bg-[#080B0A]/70 p-2.5">
                <div className="text-[10px] text-[#AAB6AF]">POD / FAR</div>
                <div className="mt-1 text-base text-[#DCE4DF]">
                  {verification.pod ?? '—'} / {verification.far ?? '—'}
                </div>
              </div>
            </div>
          )}
        </section>
      )}

      {/* Live Provider Health, Licensing & Immutable Archived Runs */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <section aria-labelledby="trust-providers-heading" className="mv-glass rounded-xl p-4 space-y-3">
          <div className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
            <h3 id="trust-providers-heading" className="font-display text-sm font-semibold text-[#DCE4DF]">
              Provider Health, Licensing & Verification
            </h3>
          </div>
          <div className="space-y-2.5">
            {providers.map((p) => (
              <div
                key={p.provider_id}
                className="rounded-lg border border-[rgba(220,228,223,0.12)] bg-[#080B0A]/75 p-3 text-xs space-y-1.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-[#DCE4DF]">{p.display_name}</span>
                  <span className={`rounded-full border px-2 py-0.5 font-mono text-[10px] uppercase ${healthBadgeStyle(p.state)}`}>
                    {p.state}
                  </span>
                </div>
                <p className="text-[11px] text-[#AAB6AF]">{p.detail}</p>
                <div className="flex flex-wrap gap-3 font-mono text-[10px] text-[#AAB6AF]">
                  <span>License: {p.license_id}</span>
                  <span>Commercial: {p.commercial_allowed === true ? 'Allowed' : p.commercial_allowed === false ? 'Restricted' : 'Pending Verification'}</span>
                  <span>Status: {p.verification_level}</span>
                  {p.latency_ms !== null && p.latency_ms !== undefined && (
                    <span>Latency: {p.latency_ms} ms</span>
                  )}
                </div>
              </div>
            ))}
          </div>
        </section>

        <section aria-labelledby="trust-archive-heading" className="mv-glass rounded-xl p-4 space-y-3">
          <div className="flex items-center gap-2">
            <Archive className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
            <h3 id="trust-archive-heading" className="font-display text-sm font-semibold text-[#DCE4DF]">
              Immutable Forecast Archive Runs
            </h3>
          </div>
          {runs.length > 0 ? (
            <div className="overflow-x-auto rounded-lg border border-[rgba(220,228,223,0.12)]">
              <table className="w-full text-left text-xs text-[#DCE4DF]">
                <thead className="bg-[#080B0A] text-[10px] uppercase tracking-wider text-[#AAB6AF]">
                  <tr>
                    <th className="px-2.5 py-2">Provider / Model</th>
                    <th className="px-2.5 py-2">Cycle</th>
                    <th className="px-2.5 py-2">Res</th>
                    <th className="px-2.5 py-2">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[rgba(220,228,223,0.08)] font-mono text-[11px]">
                  {runs.map((r, i) => (
                    <tr key={`${r.provider_id}-${r.model_id}-${r.init_time_utc}-${i}`}>
                      <td className="px-2.5 py-2">
                        <div>{r.model_id}</div>
                        <div className="text-[10px] text-[#AAB6AF]">{r.provider_id}</div>
                      </td>
                      <td className="px-2.5 py-2">{r.cycle_label}</td>
                      <td className="px-2.5 py-2 text-[#AAB6AF]">{r.spatial_resolution}</td>
                      <td className="px-2.5 py-2 text-[#C7F36B]">{r.status}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="flex items-center gap-2 rounded-lg border border-[rgba(220,228,223,0.12)] bg-[#080B0A]/65 p-3 text-xs text-[#AAB6AF]">
              <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
              No forecast cycles archived yet.
            </div>
          )}
        </section>
      </div>

      {/* Phase 7: Point-to-Point GHCN Verification & Frozen Model Backtest Splits */}
      {(p7Summary || p7Backtest) && (
        <section className="mv-panel rounded-xl p-5">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="font-display text-sm font-semibold text-[#DCE4DF]">
                Phase 7 Scientific Verification Pathways &amp; Frozen Model Backtesting
              </h3>
              <p className="text-[11px] text-[#8BA89B]">
                Strict TemporalClass.OBSERVATION matching (Point-to-Point &amp; Grid-to-Grid) with zero temporal leakage.
              </p>
            </div>
            {p7Summary && (
              <span className="rounded-full border border-amber-400/40 bg-amber-500/15 px-2.5 py-0.5 text-[11px] font-medium text-amber-200">
                {String(p7Summary.status ?? 'INSUFFICIENT_DATA')}
              </span>
            )}
          </div>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-3 text-xs">
            <div className="rounded-lg border border-white/10 bg-[#080B0A]/65 p-3">
              <div className="text-[#8BA89B]">Point-to-Point Observation Coverage</div>
              <div className="mt-1 font-mono text-[#DCE4DF]">
                Persisted Obs: {String(p7Summary?.persisted_observation_count ?? 0)} • Matched:{' '}
                {String(p7Summary?.matched_samples ?? 0)} / {String(p7Summary?.min_required_samples ?? 20)}
              </div>
              <div className="mt-1 text-[11px] text-[#8BA89B]">
                Source: {String(p7Summary?.observation_source ?? 'noaa-ghcn-daily')}
              </div>
            </div>
            <div className="rounded-lg border border-white/10 bg-[#080B0A]/65 p-3">
              <div className="text-[#8BA89B]">Frozen Model Split Boundaries</div>
              <div className="mt-1 font-mono text-[11px] text-[#DCE4DF]">
                Train: 2005–2019 • Val: 2020–2021 • Held-Out: &gt;= 2022-01-01
              </div>
              <div className="mt-1 text-[11px] text-[#8BA89B]">
                Classification: {String(p7Backtest?.classification ?? 'CONTROLLED_HISTORICAL_HINDCAST')}
              </div>
            </div>
            <div className="rounded-lg border border-white/10 bg-[#080B0A]/65 p-3">
              <div className="text-[#8BA89B]">Conditional Calibration Gate</div>
              <div className="mt-1 font-mono text-[#DCE4DF]">
                Status:{' '}
                {String(
                  (p7Summary?.calibration_readiness as Record<string, unknown> | undefined)?.status ??
                    (p7Backtest?.calibration_readiness as Record<string, unknown> | undefined)?.status ??
                    'DEFERRED',
                )}
              </div>
              <div className="mt-1 text-[11px] text-[#8BA89B]">
                Frozen checkpoints untouched; calibration deferred until &gt;=90 paired samples exist.
              </div>
            </div>
          </div>
        </section>
      )}

      {/* Phase 8: Operational Forecast Archive Monitor & Automated GFS vs IFS Verification */}
      {(p8Archive || p8ModelCmp) && (
        <section className="mv-panel rounded-xl p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="font-display text-sm font-semibold text-[#DCE4DF]">
                Phase 8 Operational Forecast Archive &amp; Automated Verification
              </h3>
              <p className="text-[11px] text-[#8BA89B]">
                Live GRIB2 point-series archival (NOAA GFS 0.25° &amp; ECMWF IFS 0.25° Open Data) matched against harmonized GHCN-Daily intervals.
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={archivingProvider !== null}
                onClick={async () => {
                  setArchivingProvider('noaa-gfs');
                  try {
                    await triggerForecastArchiveIngest({ provider_id: 'noaa-gfs', lead_hours: [0, 3, 6, 12, 18, 24] });
                    await loadTrustData(selectedLocationKey, variable);
                  } finally {
                    setArchivingProvider(null);
                  }
                }}
                className="rounded-lg border border-emerald-500/40 bg-emerald-500/15 px-3 py-1.5 text-xs font-medium text-emerald-200 hover:bg-emerald-500/25 disabled:opacity-50"
              >
                {archivingProvider === 'noaa-gfs' ? 'Archiving GFS...' : 'Archive NOAA GFS Cycle'}
              </button>
              <button
                type="button"
                disabled={archivingProvider !== null}
                onClick={async () => {
                  setArchivingProvider('ecmwf-open-data');
                  try {
                    await triggerForecastArchiveIngest({ provider_id: 'ecmwf-open-data' });
                    await loadTrustData(selectedLocationKey, variable);
                  } finally {
                    setArchivingProvider(null);
                  }
                }}
                className="rounded-lg border border-sky-500/40 bg-sky-500/15 px-3 py-1.5 text-xs font-medium text-sky-200 hover:bg-sky-500/25 disabled:opacity-50"
              >
                {archivingProvider === 'ecmwf-open-data' ? 'Probing ECMWF...' : 'Probe ECMWF IFS Cycle'}
              </button>
            </div>
          </div>

          {p8ModelCmp && p8ModelCmp.length > 0 && (
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2 text-xs">
              {p8ModelCmp.map((m) => (
                <div key={String(m.model_id)} className="rounded-lg border border-white/10 bg-[#080B0A]/65 p-3">
                  <div className="flex items-center justify-between">
                    <span className="font-mono font-semibold text-[#DCE4DF]">{String(m.model_id)}</span>
                    <span className="rounded-full border border-amber-400/40 bg-amber-500/15 px-2 py-0.5 text-[10px] text-amber-200">
                      {String(m.trust_state ?? m.status)}
                    </span>
                  </div>
                  <div className="mt-1.5 text-[#8BA89B]">
                    Forecast Pts: {String(m.forecast_points_available ?? 0)} • Obs Pts: {String(m.observation_points_available ?? 0)} • Matched: {String(m.matched_samples ?? 0)} / {String(m.min_required_samples ?? 20)}
                  </div>
                </div>
              ))}
            </div>
          )}

          {p8Archive && p8Archive.coverage.length > 0 && (
            <div className="overflow-x-auto rounded-lg border border-white/10">
              <table className="w-full text-left text-xs text-[#DCE4DF]">
                <thead className="bg-[#080B0A] text-[10px] uppercase tracking-wider text-[#8BA89B]">
                  <tr>
                    <th className="px-3 py-2">Model</th>
                    <th className="px-3 py-2">Variable</th>
                    <th className="px-3 py-2">Archived Station Points</th>
                    <th className="px-3 py-2">Valid Window (UTC)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5 font-mono text-[11px]">
                  {p8Archive.coverage.map((c, idx) => (
                    <tr key={`${String(c.model_id)}-${String(c.variable)}-${idx}`}>
                      <td className="px-3 py-2">{String(c.model_id)}</td>
                      <td className="px-3 py-2">{String(c.variable)}</td>
                      <td className="px-3 py-2 text-emerald-300">{String(c.point_count)}</td>
                      <td className="px-3 py-2 text-[#8BA89B]">
                        {String(c.min_valid_utc ?? '').slice(0, 16)} → {String(c.max_valid_utc ?? '').slice(0, 16)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}

      {/* Phase 9: Linux Worker Health, Storage Durability & Observation Interval Maturity */}
      {p9Ops && (
        <section className="mv-panel rounded-xl p-5 space-y-4">
          <div>
            <h3 className="font-display text-sm font-semibold text-[#DCE4DF]">
              Phase 9 Linux Worker Operations, Storage &amp; Observation Maturity
            </h3>
            <p className="text-[11px] text-[#8BA89B]">
              Worker heartbeats, native ecCodes Linux capability, artifact storage durability, and GHCN-Daily reporting-interval audit.
            </p>
          </div>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3 text-xs">
            <div className="rounded-lg border border-white/10 bg-[#080B0A]/65 p-3">
              <div className="text-[#8BA89B]">Worker Heartbeat &amp; Execution</div>
              {p9Ops.workers.length > 0 ? (
                <div className="mt-1 font-mono text-[11px] text-[#DCE4DF] space-y-0.5">
                  <div>
                    {String(p9Ops.workers[0].worker_id)} ({String(p9Ops.workers[0].status)}) • ecCodes:{' '}
                    {p9Ops.workers[0].eccodes_available ? 'YES' : 'NO'}
                  </div>
                  {Boolean((p9Ops as unknown as { latest_execution?: Record<string, unknown> }).latest_execution) && (() => {
                    const le = (p9Ops as unknown as { latest_execution: Record<string, unknown> }).latest_execution;
                    const failed = Array.isArray(le.failed_providers) ? le.failed_providers : [];
                    return (
                      <div className="text-[10px] text-[#8BA89B]">
                        Exec: {String(le.execution_id ?? '—')} · Status: {String(le.execution_status ?? '—')} · Timeouts:{' '}
                        {String(le.timeout_count ?? 0)} · Locks: {String(le.active_lock_count ?? 0)}
                        {failed.length > 0 ? ` · Failed: ${failed.join(', ')}` : ''}
                      </div>
                    );
                  })()}
                  {Boolean((p9Ops as unknown as { scheduled_execution?: Record<string, unknown> }).scheduled_execution) && (() => {
                    const se = (p9Ops as unknown as { scheduled_execution: Record<string, unknown> }).scheduled_execution;
                    const disc = (se.missed_cycle_discovery ?? {}) as Record<string, unknown>;
                    const missGfs = Array.isArray(disc.missing_gfs_00z) ? disc.missing_gfs_00z.length : 0;
                    const missIfs = Array.isArray(disc.missing_ecmwf_ifs_00z) ? disc.missing_ecmwf_ifs_00z.length : 0;
                    const missEns = Array.isArray(disc.missing_ecmwf_ens_00z_tp) ? disc.missing_ecmwf_ens_00z_tp.length : 0;
                    return (
                      <div className="text-[10px] text-[#C7F36B]">
                        Runner: {String(se.execution_classification ?? 'LOCAL_DEVELOPMENT')} ({se.scheduler_active ? 'ACTIVE' : 'PENDING_MAIN_MERGE'}) · Missing 00z: GFS {missGfs} / IFS {missIfs} / ENS {missEns}
                      </div>
                    );
                  })()}
                  <div className="text-[#8BA89B]">{String(p9Ops.workers[0].host_os)}</div>
                </div>
              ) : (
                <div className="mt-1 text-[#8BA89B]">No worker heartbeat recorded yet.</div>
              )}
            </div>
            <div className="rounded-lg border border-white/10 bg-[#080B0A]/65 p-3">
              <div className="text-[#8BA89B]">Artifact Storage Durability</div>
              <div className="mt-1 font-mono text-[11px] text-[#DCE4DF]">
                {String(p9Ops.storage?.backend ?? 'local_artifact_object_store')} (
                {p9Ops.storage?.durable_production_storage ? 'DURABLE' : 'DEV_LOCAL_ONLY'})
              </div>
              {Boolean(p9Ops.storage?.warning) && (
                <div className="mt-1 text-[10px] text-amber-300">{String(p9Ops.storage.warning)}</div>
              )}
            </div>
            <div className="rounded-lg border border-white/10 bg-[#080B0A]/65 p-3">
              <div className="text-[#8BA89B]">Observation Revisions Audited</div>
              <div className="mt-1 font-mono text-[#DCE4DF]">
                {String(p9Ops.observation_revision_count ?? 0)} revision records
              </div>
              <div className="mt-1 text-[11px] text-[#8BA89B]">
                Active station-variable segments: {String(p9Ops.observation_coverage?.length ?? 0)}
              </div>
            </div>
          </div>
          {Boolean((p9Ops as unknown as { capability_matrix?: Record<string, Record<string, unknown>> }).capability_matrix) && (
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4 text-[11px]">
              {Object.entries((p9Ops as unknown as { capability_matrix: Record<string, Record<string, unknown>> }).capability_matrix).map(([capKey, capVal]) => (
                <div key={capKey} className="rounded-lg border border-white/10 bg-[#080B0A]/50 p-2.5 space-y-1">
                  <div className="font-mono font-semibold uppercase text-[#DCE4DF]">{capKey.replace(/_/g, ' ')}</div>
                  <div className="text-[10px] text-[#8BA89B]">{String(capVal.note ?? '')}</div>
                  <div className="flex flex-wrap gap-1 pt-0.5">
                    {Object.entries(capVal)
                      .filter(([k]) => k !== 'note')
                      .map(([flagK, flagV]) => (
                        <span
                          key={flagK}
                          className={`rounded px-1.5 py-0.5 font-mono text-[9px] ${
                            flagV === true
                              ? 'bg-emerald-500/15 text-emerald-300'
                              : flagV === false
                                ? 'bg-amber-500/15 text-amber-200'
                                : 'bg-sky-500/15 text-sky-200'
                          }`}
                        >
                          {flagK}: {String(flagV)}
                        </span>
                      ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      )}

      {(s21Comparison || s21Verification || s21Research) && (
        <section
          aria-label="Stage 2.1 Forecast Intelligence & Calibration Readiness"
          className="rounded-xl border border-emerald-500/20 bg-[#0D1311]/90 p-5 space-y-4"
        >
          <div>
            <h3 className="text-sm font-semibold text-[#F4F7F5] flex items-center gap-2">
              <GitCompare className="h-4 w-4 text-[#C7F36B]" />
              Stage 2.1 Forecast Intelligence, Inter-Model Disagreement & Calibration Readiness
            </h3>
            <p className="text-[11px] text-[#8BA89B]">
              Equivalent valid-time comparison, cluster-bootstrap uncertainty, calibration sufficiency, and ERA5/CMIP6 research readiness.
            </p>
          </div>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3 text-xs">
            <div className="rounded-lg border border-white/10 bg-[#080B0A]/65 p-3">
              <div className="text-[#8BA89B]">Valid-Time Inter-Model Disagreement</div>
              <div className="mt-1 font-mono text-[#DCE4DF]">
                {s21Comparison?.mean_intermodel_disagreement !== null && s21Comparison?.mean_intermodel_disagreement !== undefined
                  ? `Mean |GFS − IFS|: ${String(s21Comparison.mean_intermodel_disagreement)}`
                  : 'Insufficient overlapping valid times'}
              </div>
              <div className="mt-1 text-[11px] text-[#8BA89B]">
                Compatible slots: {String(s21Comparison?.compatible_pair_slots ?? 0)} / {String(s21Comparison?.total_valid_slots ?? 0)}
              </div>
            </div>
            <div className="rounded-lg border border-white/10 bg-[#080B0A]/65 p-3">
              <div className="text-[#8BA89B]">Statistical Calibration Readiness</div>
              <div className="mt-1 font-mono text-amber-300">
                {String((s21Verification?.calibration_readiness as Record<string, unknown> | undefined)?.overall_status ?? 'DEFERRED')}
              </div>
              <div className="mt-1 text-[11px] text-[#8BA89B]">
                Requires ≥ 30 independent init cycles and ≥ 120 matched pairs before post-processing.
              </div>
            </div>
            <div className="rounded-lg border border-white/10 bg-[#080B0A]/65 p-3">
              <div className="text-[#8BA89B]">Stage 2.2 ERA5 & Stage 2.3 CMIP6</div>
              <div className="mt-1 font-mono text-[11px] text-[#DCE4DF]">
                ERA5: {String((s21Research?.stage_2_2_era5 as Record<string, unknown> | undefined)?.status ?? 'CREDENTIALS_MISSING')}
              </div>
              <div className="mt-1 font-mono text-[11px] text-[#8BA89B]">
                CMIP6: {String((s21Research?.stage_2_3_cmip6 as Record<string, unknown> | undefined)?.status ?? 'METADATA_DESIGN_READY_NOT_INGESTED')}
              </div>
            </div>
          </div>

          {Boolean(s21dSummaries || s21dProbVerif) && (
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2 text-xs">
              <div className="rounded-lg border border-white/10 bg-[#080B0A]/65 p-3 space-y-1">
                <div className="text-[#8BA89B]">ECMWF IFS Ensemble Archive & Summary (Persisted)</div>
                {Array.isArray(s21dSummaries?.summaries) && s21dSummaries.summaries.length > 0 ? (
                  (() => {
                    const top = s21dSummaries.summaries[0] as Record<string, unknown>;
                    const probTop = (Array.isArray(s21dSummaries?.probabilities) && s21dSummaries.probabilities.length > 0
                      ? (s21dSummaries.probabilities[0] as Record<string, unknown>)
                      : null);
                    return (
                      <>
                        <div className="font-mono text-[11px] text-[#DCE4DF]">
                          Mean: {String(top.mean_value)} {String(top.unit)} · Spread: {String(top.spread)} · P10–P90: {String(top.p10)}–{String(top.p90)}
                        </div>
                        <div className="text-[11px] text-[#8BA89B]">
                          Members: {String(top.member_count_valid)}/{String(top.member_count_expected)} ({String(top.data_completeness_pct)}%) · Cycles: {String(Array.isArray(s21dSummaries?.cycles) ? s21dSummaries.cycles.length : 0)}
                        </div>
                        {probTop && (
                          <div className="text-[11px] text-[#C7F36B] font-mono">
                            P({String(probTop.event_id)} ≥ {String(probTop.threshold)} {String(probTop.unit)}): {String(probTop.probability)} ({String(probTop.exceeding_members)}/{String(probTop.member_count_valid)})
                          </div>
                        )}
                      </>
                    );
                  })()
                ) : (
                  <div className="text-[11px] text-[#8BA89B]">No persisted ensemble summary for this filter yet.</div>
                )}
              </div>
              <div className="rounded-lg border border-white/10 bg-[#080B0A]/65 p-3 space-y-1">
                <div className="text-[#8BA89B]">Probabilistic Verification Lifecycle (Brier & CRPS)</div>
                <div className="font-mono text-[11px] text-amber-300">
                  Status: {String(s21dProbVerif?.sufficiency_state ?? 'INSUFFICIENT_SAMPLES')} · Verified pairs: {String(s21dProbVerif?.verified_pairs ?? 0)} · Init cycles: {String(s21dProbVerif?.unique_init_cycles ?? 0)}/30 · Calibration: {String(s21dProbVerif?.calibration_status ?? 'DEFERRED')}
                </div>
                <div className="text-[11px] text-[#8BA89B]">
                  Brier: {s21dProbVerif?.brier_score !== null && s21dProbVerif?.brier_score !== undefined ? String(s21dProbVerif.brier_score) : 'Suppressed (<120 pairs / <30 cycles)'} · CRPS: {s21dProbVerif?.crps !== null && s21dProbVerif?.crps !== undefined ? String(s21dProbVerif.crps) : 'Suppressed'}
                </div>
                {Boolean(s21dProbVerif?.lifecycle_counts) && (
                  <div className="font-mono text-[10px] text-[#8BA89B]">
                    Lifecycle: {JSON.stringify(s21dProbVerif?.lifecycle_counts)}
                  </div>
                )}
              </div>
            </div>
          )}

          {sixPopReadiness && sixPopReadiness.length > 0 && (
            <div className="space-y-2">
              {sixPopMeta && (
                <div className="rounded-lg border border-white/10 bg-[#080B0A]/65 px-3 py-2 text-[11px] font-mono text-[#DCE4DF] flex flex-wrap gap-x-4 gap-y-1">
                  <span>
                    24h Precip Status:{' '}
                    <strong className="text-[#C7F36B]">
                      {String(sixPopMeta.first_24h_precipitation_match_status ?? 'UNKNOWN')}
                    </strong>
                  </span>
                  {Boolean(sixPopMeta.wmo_synop_freshness) && (() => {
                    const sf = sixPopMeta.wmo_synop_freshness as Record<string, unknown>;
                    return (
                      <span className="text-[#8BA89B]">
                        WMO SYNOP (03Z): {String(sf.total_reports ?? sf.valid_24h_rows ?? 0)} total ·{' '}
                        {String(sf.valid_india_03z_reports ?? sf.valid_24h_rows ?? 0)} India 03Z ·{' '}
                        {String(sf.standard_7r24_reports ?? 0)} 7R24 · {String(sf.trace_rows ?? 0)} trace ·{' '}
                        {String(sf.missing_or_invalid_reports ?? 0)} missing · {String(sf.station_coverage ?? 0)} stns · latest{' '}
                        {String(sf.latest_obs_date_utc ?? '—')}
                      </span>
                    );
                  })()}
                  {Boolean(sixPopMeta.gfs_tp_detail || sixPopMeta.ifs_tp_detail || sixPopMeta.ens_tp_detail) && (() => {
                    const g = (sixPopMeta.gfs_tp_detail ?? {}) as Record<string, unknown>;
                    const i = (sixPopMeta.ifs_tp_detail ?? {}) as Record<string, unknown>;
                    const e = (sixPopMeta.ens_tp_detail ?? {}) as Record<string, unknown>;
                    return (
                      <span className="text-[#8BA89B]">
                        24h TP Skill (Exploratory): GFS MAE {String(g.mae ?? '—')}/RMSE {String(g.rmse ?? '—')}/Bias {String(g.mean_bias ?? '—')} mm · IFS MAE {String(i.mae ?? '—')}/RMSE {String(i.rmse ?? '—')}/Bias {String(i.mean_bias ?? '—')} mm · ENS Mean MAE {String(e.ensemble_mean_mae ?? '—')} mm
                      </span>
                    );
                  })()}
                  {Boolean(sixPopMeta.accumulation_integrity) && (
                    <span className="text-[#8BA89B]">
                      Interval Reconstruction: metadata-driven (GFS:{' '}
                      {JSON.stringify((sixPopMeta.accumulation_integrity as Record<string, unknown>).gfs_methods ?? {})}, IFS:{' '}
                      {JSON.stringify((sixPopMeta.accumulation_integrity as Record<string, unknown>).ifs_methods ?? {})})
                    </span>
                  )}
                </div>
              )}
              <div className="overflow-x-auto rounded-lg border border-white/10">
              <table className="w-full text-left text-xs text-[#DCE4DF]" aria-label="Stage 2.1E Six-Population Verification Readiness">
                <thead className="bg-[#080B0A] text-[10px] uppercase tracking-wider text-[#8BA89B]">
                  <tr>
                    <th className="px-3 py-2">Population</th>
                    <th className="px-3 py-2">Observation Source</th>
                    <th className="px-3 py-2 text-right">Init Cycles</th>
                    <th className="px-3 py-2 text-right">Matched Pairs</th>
                    <th className="px-3 py-2 text-right">Deficit</th>
                    <th className="px-3 py-2">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5 font-mono text-[11px]">
                  {sixPopReadiness.map((pop) => (
                    <tr key={String(pop.population)}>
                      <td className="px-3 py-2">{String(pop.population)}</td>
                      <td className="px-3 py-2 text-[#8BA89B]">{String(pop.observation_source)}</td>
                      <td className="px-3 py-2 text-right">{String(pop.init_cycles)} / {String(pop.min_cycles_required)}</td>
                      <td className="px-3 py-2 text-right">{String(pop.matched_pairs)} / {String(pop.min_pairs_required)}</td>
                      <td className="px-3 py-2 text-right text-[#8BA89B]">-{String(pop.deficit_cycles ?? Math.max(0, 30 - Number(pop.init_cycles ?? 0)))}c / -{String(pop.deficit_pairs ?? Math.max(0, 120 - Number(pop.matched_pairs ?? 0)))}p</td>
                      <td className="px-3 py-2 text-amber-300">{String(pop.status)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              </div>
            </div>
          )}
          <div className="flex flex-wrap items-center gap-2 border-t border-white/10 pt-3 text-[11px]">
            <span className="text-[#8BA89B]">Research Exports &amp; Skill API:</span>
            <a
              href={`/api/forecast-intelligence/comparison/export?location_key=${encodeURIComponent(selectedLocationKey || 'bengaluru')}&variable=${encodeURIComponent(variable === 'tp' ? 'tp' : 't2m')}&fmt=csv`}
              className="rounded border border-white/15 bg-[#080B0A] px-2.5 py-1 text-emerald-300 hover:bg-white/5"
            >
              Export Comparison CSV
            </a>
            <a
              href={`/api/forecast-intelligence/comparison/export?location_key=${encodeURIComponent(selectedLocationKey || 'bengaluru')}&variable=${encodeURIComponent(variable === 'tp' ? 'tp' : 't2m')}&fmt=json`}
              className="rounded border border-white/15 bg-[#080B0A] px-2.5 py-1 text-emerald-300 hover:bg-white/5"
            >
              Export Comparison JSON
            </a>
            <a
              href={`/api/forecast-intelligence/skill-report?location_key=${encodeURIComponent(selectedLocationKey || 'bengaluru')}&variable=${encodeURIComponent(variable === 'tp' ? 'tp' : 't2m')}`}
              target="_blank"
              rel="noreferrer"
              className="rounded border border-white/15 bg-[#080B0A] px-2.5 py-1 text-[#DCE4DF] hover:bg-white/5"
            >
              View Skill &amp; Uncertainty JSON
            </a>
          </div>
        </section>
      )}
    </div>
  );
};
