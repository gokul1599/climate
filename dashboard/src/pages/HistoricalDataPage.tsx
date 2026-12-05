import React, { useCallback, useEffect, useState } from 'react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Database, Download, History, Play, RefreshCw, ShieldAlert } from 'lucide-react';
import {
  CentralProviderEntry,
  fetchCentralProviders,
  fetchHistoricalJobs,
  fetchHistoricalSeries,
  fetchObservationCatalogue,
  fetchObservationStations,
  HistoricalIngestionJob,
  HistoricalSeriesResponse,
  ObservationCatalogueEntry,
  ObservationStationEntry,
  triggerGhcnIngest,
  triggerHistoricalIngest,
} from '../services/api';

const LOCATIONS = [
  { key: 'mumbai', label: 'Mumbai' },
  { key: 'delhi', label: 'New Delhi' },
  { key: 'chennai', label: 'Chennai' },
  { key: 'kolkata', label: 'Kolkata' },
  { key: 'bengaluru', label: 'Bengaluru' },
  { key: 'hyderabad', label: 'Hyderabad' },
  { key: 'pune', label: 'Pune' },
  { key: 'ahmedabad', label: 'Ahmedabad' },
];

const VARIABLES = [
  { key: 't2m', label: '2m Mean Temperature (degC)' },
  { key: 't2m_max', label: '2m Max Temperature (degC)' },
  { key: 't2m_min', label: '2m Min Temperature (degC)' },
  { key: 'tp', label: 'Precipitation (mm/day)' },
  { key: 'rh', label: 'Relative Humidity (%)' },
  { key: 'ws10m', label: '10m Wind Speed (m/s)' },
  { key: 'sw_down', label: 'Solar Downwelling (W/m2)' },
];

function statusBadgeClass(status: string): string {
  switch (status) {
    case 'HEALTHY':
    case 'COMPLETED':
      return 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300';
    case 'ACCESS_REQUIRES_CREDENTIALS':
    case 'NOT_CONFIGURED':
      return 'border-amber-500/40 bg-amber-500/15 text-amber-300';
    case 'DEGRADED':
    case 'STALE':
    case 'FAILED':
      return 'border-rose-500/40 bg-rose-500/15 text-rose-300';
    default:
      return 'border-slate-500/40 bg-slate-500/15 text-slate-300';
  }
}

export const HistoricalDataPage: React.FC = () => {
  const [providers, setProviders] = useState<CentralProviderEntry[]>([]);
  const [jobs, setJobs] = useState<HistoricalIngestionJob[]>([]);
  const [series, setSeries] = useState<HistoricalSeriesResponse | null>(null);
  const [obsCatalogue, setObsCatalogue] = useState<ObservationCatalogueEntry[]>([]);
  const [obsStations, setObsStations] = useState<ObservationStationEntry[]>([]);
  const [ingestingGhcn, setIngestingGhcn] = useState<boolean>(false);
  const [era5Research, setEra5Research] = useState<Record<string, unknown> | null>(null);
  const [era5Baseline, setEra5Baseline] = useState<Record<string, unknown> | null>(null);
  const [climStatus, setClimStatus] = useState<Record<string, unknown> | null>(null);
  const [climNormals, setClimNormals] = useState<Record<string, unknown>[]>([]);
  const [climDataset, setClimDataset] = useState<string>('open-meteo-era5');
  const [climLocation, setClimLocation] = useState<string>('hyderabad');
  const [climPeriodType, setClimPeriodType] = useState<'seasonal' | 'monthly' | 'annual'>('seasonal');
  const [anomVariable, setAnomVariable] = useState<string>('tp');
  const [anomPeriodCode, setAnomPeriodCode] = useState<string>('JJAS');
  const [anomObserved, setAnomObserved] = useState<string>('750');
  const [anomResult, setAnomResult] = useState<Record<string, unknown> | null>(null);
  const [anomLoading, setAnomLoading] = useState<boolean>(false);
  const [trendResult, setTrendResult] = useState<Record<string, unknown> | null>(null);
  const [extremesResult, setExtremesResult] = useState<Record<string, unknown> | null>(null);
  const [cmip6Plan, setCmip6Plan] = useState<Record<string, unknown> | null>(null);
  const [cmip6Disc, setCmip6Disc] = useState<Record<string, unknown> | null>(null);
  const [s2Loading, setS2Loading] = useState<boolean>(false);
  const [s2Error, setS2Error] = useState<string | null>(null);

  const [providerId, setProviderId] = useState<string>('nasa-power');
  const [locationKey, setLocationKey] = useState<string>('mumbai');
  const [variable, setVariable] = useState<string>('t2m');
  const [aggregation, setAggregation] = useState<'daily' | 'monthly'>('daily');
  const [startDate, setStartDate] = useState<string>('2026-11-01');
  const [endDate, setEndDate] = useState<string>('2026-11-15');

  const [loading, setLoading] = useState<boolean>(true);
  const [ingesting, setIngesting] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [ingestBanner, setIngestBanner] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [provRes, jobsRes, seriesRes, catRes, stnRes, era5Res, baseRes, backfillRes, climRes] = await Promise.all([
        fetchCentralProviders(),
        fetchHistoricalJobs(15),
        fetchHistoricalSeries({ locationKey, variable, aggregation }),
        typeof fetchObservationCatalogue === 'function'
          ? fetchObservationCatalogue().catch(() => null)
          : Promise.resolve(null),
        typeof fetchObservationStations === 'function'
          ? fetchObservationStations().catch(() => null)
          : Promise.resolve(null),
        typeof fetch === 'function'
          ? fetch('/api/climate-research/datasets')
              .then((r) => (r.ok ? r.json() : null))
              .catch(() => null)
          : Promise.resolve(null),
        typeof fetch === 'function'
          ? fetch(`/api/climate-research/baselines?location_key=${encodeURIComponent(locationKey)}&variable=${encodeURIComponent(variable)}`)
              .then((r) => (r.ok ? r.json() : null))
              .catch(() => null)
          : Promise.resolve(null),
        typeof fetch === 'function'
          ? fetch('/api/climate-research/backfill/status')
              .then((r) => (r.ok ? r.json() : null))
              .catch(() => null)
          : Promise.resolve(null),
        typeof fetch === 'function'
          ? fetch(`/api/climate-research/climatology?dataset_id=${encodeURIComponent(climDataset)}&location_key=${encodeURIComponent(climLocation)}&period_type=${encodeURIComponent(climPeriodType)}`)
              .then((r) => (r.ok ? r.json() : null))
              .catch(() => null)
          : Promise.resolve(null),
      ]);
      setProviders(provRes.providers ?? []);
      setJobs(jobsRes.jobs ?? []);
      setSeries(seriesRes);
      if (catRes) setObsCatalogue(catRes.catalogue ?? []);
      if (stnRes) setObsStations(stnRes.stations ?? []);
      if (era5Res) setEra5Research(era5Res);
      if (baseRes) setEra5Baseline(baseRes);
      if (backfillRes) setClimStatus(backfillRes);
      if (climRes) setClimNormals((climRes.normals as Record<string, unknown>[] | undefined) ?? []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load Phase 6 historical data');
    } finally {
      setLoading(false);
    }
  }, [locationKey, variable, aggregation, climDataset, climLocation, climPeriodType]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleIngest = async (e: React.FormEvent) => {
    e.preventDefault();
    setIngesting(true);
    setError(null);
    setIngestBanner(null);
    try {
      const job = await triggerHistoricalIngest({
        provider_id: providerId,
        location_key: locationKey,
        start_date: startDate,
        end_date: endDate,
        variables: ['t2m', 't2m_max', 't2m_min', 'tp', 'rh', 'ws10m', 'sw_down'],
      });
      setIngestBanner(
        job.status === 'ACCESS_REQUIRES_CREDENTIALS'
          ? `Job ${job.job_id}: ${job.status} (configure CDSAPI_KEY for Copernicus CDS ERA5)`
          : `Job ${job.job_id}: ${job.status} (${job.records_ingested} records ingested)`,
      );
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Historical ingestion failed');
    } finally {
      setIngesting(false);
    }
  };

  const handleDownloadCsv = () => {
    if (!series || series.points.length === 0) return;
    const header = 'valid_date,value,unit,temporal_class,provisional_status,quality_flag\n';
    const body = series.points
      .map(
        (pt) =>
          `${pt.valid_date},${pt.value ?? ''},${pt.unit},${pt.temporal_class},${pt.provisional_status},${pt.quality_flag}`,
      )
      .join('\n');
    const blob = new Blob([header + body], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `monsoonverse_${series.location_key}_${series.variable}_${series.aggregation}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const chartData = (series?.points ?? []).map((pt) => ({
    date: pt.valid_date,
    value: pt.value,
    quality: pt.quality_flag,
  }));

  const handleGhcnIngest = async (locKey: string) => {
    setIngestingGhcn(true);
    setError(null);
    try {
      const res = await triggerGhcnIngest({
        location_key: locKey,
        start_date: '2026-10-01',
        end_date: '2026-11-20',
      });
      setIngestBanner(
        `GHCN-Daily Observation Ingest (${String(res.station_id)}): ${String(res.rows_persisted)} station observation rows persisted (TemporalClass: observation)`,
      );
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'GHCN observation ingestion failed');
    } finally {
      setIngestingGhcn(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="mv-panel rounded-xl p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2.5">
              <History className="h-5 w-5 text-emerald-400" />
              <h1 className="font-display text-lg font-semibold text-[#DCE4DF]">
                Historical Data Explorer &amp; Central Provider Registry
              </h1>
              <span className="rounded-full border border-sky-500/40 bg-sky-500/15 px-2.5 py-0.5 text-[11px] font-medium uppercase tracking-wide text-sky-300">
                REANALYSIS
              </span>
            </div>
            <p className="mt-1.5 text-xs text-[#8BA89B]">
              Bounded historical climate ingestion (NASA POWER MERRA-2/CERES live &amp; Copernicus CDS ERA5 gated)
              with strict provenance tracking. Reanalysis series are never labeled as station observations or used as
              forecast verification ground truth.
            </p>
          </div>
          <button
            type="button"
            onClick={() => void loadAll()}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-1.5 text-xs font-medium text-emerald-300 hover:bg-emerald-500/20 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>
        {error && (
          <div className="mt-3 flex items-center gap-2 rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-xs text-rose-200">
            <ShieldAlert className="h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}
        {ingestBanner && (
          <div className="mt-3 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-200">
            {ingestBanner}
          </div>
        )}
      </div>

      {/* Bounded Historical Ingestion Form + Series Explorer */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        {/* Ingestion Trigger */}
        <form onSubmit={handleIngest} className="mv-panel space-y-4 rounded-xl p-5">
          <div className="flex items-center gap-2">
            <Database className="h-4 w-4 text-emerald-400" />
            <h2 className="font-display text-sm font-semibold text-[#DCE4DF]">
              Bounded Historical Ingestion
            </h2>
          </div>

          <div className="space-y-3 text-xs">
            <label className="block">
              <span className="mb-1 block text-[#8BA89B]">Provider</span>
              <select
                value={providerId}
                onChange={(e) => setProviderId(e.target.value)}
                className="w-full rounded-lg border border-white/10 bg-[#0B1410] px-3 py-2 text-[#DCE4DF]"
              >
                <option value="nasa-power">NASA POWER (Live, No Key)</option>
                <option value="copernicus-cds-era5">Copernicus CDS ERA5 (Key Gated)</option>
                <option value="copernicus-cds-era5-land">Copernicus CDS ERA5-Land (Key Gated)</option>
              </select>
            </label>

            <label className="block">
              <span className="mb-1 block text-[#8BA89B]">Location</span>
              <select
                value={locationKey}
                onChange={(e) => setLocationKey(e.target.value)}
                className="w-full rounded-lg border border-white/10 bg-[#0B1410] px-3 py-2 text-[#DCE4DF]"
              >
                {LOCATIONS.map((loc) => (
                  <option key={loc.key} value={loc.key}>
                    {loc.label}
                  </option>
                ))}
              </select>
            </label>

            <div className="grid grid-cols-2 gap-2">
              <label className="block">
                <span className="mb-1 block text-[#8BA89B]">Start Date</span>
                <input
                  type="date"
                  value={startDate}
                  onChange={(e) => setStartDate(e.target.value)}
                  className="w-full rounded-lg border border-white/10 bg-[#0B1410] px-2.5 py-2 text-[#DCE4DF]"
                />
              </label>
              <label className="block">
                <span className="mb-1 block text-[#8BA89B]">End Date</span>
                <input
                  type="date"
                  value={endDate}
                  onChange={(e) => setEndDate(e.target.value)}
                  className="w-full rounded-lg border border-white/10 bg-[#0B1410] px-2.5 py-2 text-[#DCE4DF]"
                />
              </label>
            </div>

            <button
              type="submit"
              disabled={ingesting}
              className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" />
              {ingesting ? 'Ingesting Historical Data...' : 'Run Historical Ingest'}
            </button>
          </div>
        </form>

        {/* Time-Series Explorer */}
        <div className="mv-panel rounded-xl p-5 xl:col-span-2">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-display text-sm font-semibold text-[#DCE4DF]">
                Reanalysis Time-Series Explorer
              </h2>
              <p className="text-[11px] text-[#8BA89B]">
                {series ? `${series.points.length} points • Missing: ${series.missing_count}` : 'Loading series...'}
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2 text-xs">
              <select
                value={variable}
                onChange={(e) => setVariable(e.target.value)}
                className="rounded-lg border border-white/10 bg-[#0B1410] px-2.5 py-1.5 text-[#DCE4DF]"
              >
                {VARIABLES.map((v) => (
                  <option key={v.key} value={v.key}>
                    {v.label}
                  </option>
                ))}
              </select>

              <div className="inline-flex rounded-lg border border-white/10 bg-[#0B1410] p-0.5">
                {(['daily', 'monthly'] as const).map((agg) => (
                  <button
                    key={agg}
                    type="button"
                    onClick={() => setAggregation(agg)}
                    className={`rounded-md px-2.5 py-1 capitalize ${
                      aggregation === agg ? 'bg-emerald-600 text-white' : 'text-[#8BA89B]'
                    }`}
                  >
                    {agg}
                  </button>
                ))}
              </div>

              <button
                type="button"
                onClick={handleDownloadCsv}
                disabled={!series || series.points.length === 0}
                className="inline-flex items-center gap-1 rounded-lg border border-white/15 px-2.5 py-1.5 text-[#DCE4DF] hover:bg-white/5 disabled:opacity-40"
              >
                <Download className="h-3.5 w-3.5" />
                CSV
              </button>
            </div>
          </div>

          <div className="h-64 w-full">
            {chartData.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={chartData}>
                  <defs>
                    <linearGradient id="histSeriesFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#10B981" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#10B981" stopOpacity={0.02} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.08)" />
                  <XAxis dataKey="date" stroke="#8BA89B" tick={{ fontSize: 11 }} />
                  <YAxis stroke="#8BA89B" tick={{ fontSize: 11 }} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#0B1410',
                      border: '1px solid rgba(255,255,255,0.12)',
                      borderRadius: '8px',
                      fontSize: '12px',
                    }}
                  />
                  <Area
                    type="monotone"
                    dataKey="value"
                    stroke="#10B981"
                    fill="url(#histSeriesFill)"
                    strokeWidth={2}
                    connectNulls={false}
                  />
                </AreaChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex h-full items-center justify-center rounded-lg border border-dashed border-white/10 text-xs text-[#8BA89B]">
                No ingested historical points yet for {locationKey} ({variable}). Run a NASA POWER ingest to populate.
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Recent Ingestion Jobs */}
      <div className="mv-panel rounded-xl p-5">
        <h2 className="mb-3 font-display text-sm font-semibold text-[#DCE4DF]">
          Recent Historical Ingestion Jobs
        </h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-white/10 text-[#8BA89B]">
              <tr>
                <th className="py-2 pr-4">Job ID</th>
                <th className="py-2 pr-4">Provider</th>
                <th className="py-2 pr-4">Location</th>
                <th className="py-2 pr-4">Window</th>
                <th className="py-2 pr-4">Records</th>
                <th className="py-2 pr-4">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5 text-[#DCE4DF]">
              {jobs.map((job) => (
                <tr key={job.job_id}>
                  <td className="py-2 pr-4 font-mono text-[11px]">{job.job_id}</td>
                  <td className="py-2 pr-4">{job.provider_id}</td>
                  <td className="py-2 pr-4 capitalize">{job.location_key}</td>
                  <td className="py-2 pr-4">
                    {job.start_date} → {job.end_date}
                  </td>
                  <td className="py-2 pr-4">{job.records_ingested}</td>
                  <td className="py-2 pr-4">
                    <span className={`rounded-full border px-2 py-0.5 text-[11px] ${statusBadgeClass(job.status)}`}>
                      {job.status}
                    </span>
                  </td>
                </tr>
              ))}
              {jobs.length === 0 && (
                <tr>
                  <td colSpan={6} className="py-4 text-center text-[#8BA89B]">
                    No historical ingestion jobs recorded yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Central Provider Registry */}
      <div className="mv-panel rounded-xl p-5">
        <h2 className="mb-3 font-display text-sm font-semibold text-[#DCE4DF]">
          Central Climate Data Provider Registry ({providers.length})
        </h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-white/10 text-[#8BA89B]">
              <tr>
                <th className="py-2 pr-4">Provider</th>
                <th className="py-2 pr-4">Coverage &amp; Resolution</th>
                <th className="py-2 pr-4">Auth</th>
                <th className="py-2 pr-4">License</th>
                <th className="py-2 pr-4">Health Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5 text-[#DCE4DF]">
              {providers.map((p) => (
                <tr key={p.provider_id}>
                  <td className="py-2.5 pr-4">
                    <div className="font-medium">{p.display_name}</div>
                    <div className="font-mono text-[11px] text-[#8BA89B]">{p.provider_id}</div>
                  </td>
                  <td className="py-2.5 pr-4 text-[#8BA89B]">
                    <div>{p.geographic_coverage}</div>
                    <div className="text-[11px]">
                      {p.spatial_resolution} • {p.temporal_resolution}
                    </div>
                  </td>
                  <td className="py-2.5 pr-4">
                    {p.auth_required ? (p.credentials_configured ? 'Configured' : 'Key Required') : 'Open / No Key'}
                  </td>
                  <td className="py-2.5 pr-4">{p.license_id}</td>
                  <td className="py-2.5 pr-4">
                    <span className={`rounded-full border px-2 py-0.5 text-[11px] ${statusBadgeClass(p.health_status)}`}>
                      {p.health_status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Phase 7: India Observation Source Catalogue & Live GHCN-Daily Station Network */}
      {obsCatalogue.length > 0 && (
        <div className="mv-panel rounded-xl p-5">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-display text-sm font-semibold text-[#DCE4DF]">
                India Observation Source Catalogue (TemporalClass: OBSERVATION)
              </h2>
              <p className="text-[11px] text-[#8BA89B]">
                Independent ground-station &amp; gridded observation products with licensing and TLS/access audit.
              </p>
            </div>
            <button
              type="button"
              onClick={() => void handleGhcnIngest(locationKey)}
              disabled={ingestingGhcn}
              className="rounded-lg border border-sky-500/40 bg-sky-500/15 px-3 py-1.5 text-xs font-medium text-sky-200 hover:bg-sky-500/25 disabled:opacity-50"
            >
              {ingestingGhcn ? 'Ingesting GHCN Station...' : `Ingest Live GHCN-Daily (${locationKey})`}
            </button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-white/10 text-[#8BA89B]">
                <tr>
                  <th className="py-2 pr-4">Dataset</th>
                  <th className="py-2 pr-4">Resolution &amp; Time Convention</th>
                  <th className="py-2 pr-4">License / Redistribution</th>
                  <th className="py-2 pr-4">Availability</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5 text-[#DCE4DF]">
                {obsCatalogue.map((c) => (
                  <tr key={c.dataset_id}>
                    <td className="py-2 pr-4">
                      <div className="font-medium">{c.product_name}</div>
                      <div className="font-mono text-[11px] text-[#8BA89B]">{c.dataset_id}</div>
                    </td>
                    <td className="py-2 pr-4 text-[#8BA89B]">
                      <div>{c.spatial_resolution}</div>
                      <div className="text-[11px]">{c.time_convention}</div>
                    </td>
                    <td className="py-2 pr-4 text-[#8BA89B]">
                      <div>{c.license_id}</div>
                      <div className="text-[11px]">
                        Redistribution: {c.redistribution_permitted ? 'Permitted' : 'Restricted'}
                      </div>
                    </td>
                    <td className="py-2 pr-4">
                      <span className={`rounded-full border px-2 py-0.5 text-[11px] ${statusBadgeClass(c.availability_status === 'HEALTHY_LIVE' ? 'HEALTHY' : 'DEGRADED')}`}>
                        {c.availability_status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {obsStations.length > 0 && (
            <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
              {obsStations.map((s) => (
                <div key={s.station_id} className="rounded-lg border border-white/10 bg-[#0B1410] p-2.5 text-[11px]">
                  <div className="font-medium text-[#DCE4DF]">{s.name}</div>
                  <div className="font-mono text-[#8BA89B]">{s.station_id} (WMO {s.wmo_id})</div>
                  <div className="mt-1 text-emerald-300">Persisted obs: {s.persisted_observations}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {(era5Research || era5Baseline) && (
        <div className="mv-panel rounded-xl p-5 space-y-3" aria-label="Stage 2.2A ERA5 & ERA5-Land Historical Research">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-display text-sm font-semibold text-[#DCE4DF]">
                Stage 2.2A ERA5 &amp; ERA5-Land Reanalysis Foundation
              </h2>
              <p className="text-[11px] text-[#8BA89B]">
                Weather data by Open-Meteo.com · CC BY 4.0 (Non-Commercial Free Tier · Processed Reanalysis Time Series)
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <span className="rounded-full border border-emerald-500/40 bg-emerald-500/15 px-2.5 py-0.5 font-mono text-[11px] text-emerald-300">
                Open-Meteo: ACTIVE (No-Key)
              </span>
              <span className="rounded-full border border-slate-500/40 bg-slate-500/15 px-2.5 py-0.5 font-mono text-[11px] text-slate-300">
                CDS Fallback: {String((era5Research?.cds_access as Record<string, unknown> | undefined)?.status ?? 'CREDENTIALS_MISSING')}
              </span>
            </div>
          </div>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3 text-xs">
            <div className="rounded-lg border border-white/10 bg-[#0B1410] p-3">
              <div className="text-[#8BA89B]">Open-Meteo ERA5 (0.25°)</div>
              <div className="mt-1 font-mono text-[11px] text-[#DCE4DF]">DOI: 10.24381/cds.adbb2d47 · CC BY 4.0</div>
              <div className="mt-1 text-[11px] text-emerald-300">
                {(() => {
                  const list = (era5Research?.persisted_open_meteo_summary as Record<string, unknown>[] | undefined) ?? [];
                  const row = list.find((r) => r.dataset_id === 'open-meteo-era5');
                  return row ? `Persisted: ${String(row.rows)} daily rows (${String(row.min_date)} → ${String(row.max_date)})` : 'Hourly from 1940 (Reanalysis)';
                })()}
              </div>
            </div>
            <div className="rounded-lg border border-white/10 bg-[#0B1410] p-3">
              <div className="text-[#8BA89B]">Open-Meteo ERA5-Land (0.1° / ~9 km)</div>
              <div className="mt-1 font-mono text-[11px] text-[#DCE4DF]">DOI: 10.24381/cds.e2161bac · CC BY 4.0</div>
              <div className="mt-1 text-[11px] text-emerald-300">
                {(() => {
                  const list = (era5Research?.persisted_open_meteo_summary as Record<string, unknown>[] | undefined) ?? [];
                  const row = list.find((r) => r.dataset_id === 'open-meteo-era5-land');
                  return row ? `Persisted: ${String(row.rows)} daily rows (${String(row.min_date)} → ${String(row.max_date)})` : 'Soil temp & moisture (0–255 cm)';
                })()}
              </div>
            </div>
            <div className="rounded-lg border border-white/10 bg-[#0B1410] p-3">
              <div className="text-[#8BA89B]">WMO 1991–2020 Standard Normal</div>
              <div className="mt-1 font-mono text-[11px] text-amber-300">
                Status: {String((era5Baseline?.baseline as Record<string, unknown> | undefined)?.status ?? 'INSUFFICIENT_DATA')}
              </div>
              <div className="mt-1 text-[11px] text-[#8BA89B]">
                Completeness: {String((era5Baseline?.baseline as Record<string, unknown> | undefined)?.completeness_pct ?? 0)}%
              </div>
            </div>
          </div>
        </div>
      )}

      {climStatus && (
        <div className="mv-panel rounded-xl p-5 space-y-4" aria-label="Stage 2.2B 30-Year Telangana Climatology">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-display text-sm font-semibold text-[#DCE4DF]">
                Stage 2.2B · 30-Year Telangana Climatology Pipeline (1991–2020)
              </h2>
              <p className="text-[11px] text-[#8BA89B]">
                <a
                  href="https://open-meteo.com/"
                  target="_blank"
                  rel="noreferrer"
                  className="underline hover:text-[#DCE4DF]"
                >
                  Weather data by Open-Meteo.com
                </a>{' '}
                ·{' '}
                <a
                  href="https://creativecommons.org/licenses/by/4.0/"
                  target="_blank"
                  rel="noreferrer"
                  className="underline hover:text-[#DCE4DF]"
                >
                  CC BY 4.0
                </a>{' '}
                · Non-Commercial Free Tier (Paid key or authorized source required for commercial operation)
              </p>
            </div>
            <span className="rounded-full border border-emerald-500/40 bg-emerald-500/15 px-2.5 py-0.5 font-mono text-[11px] text-emerald-300">
              Gridded Reanalysis · WMO No. 1203 Method Criteria
            </span>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4 text-xs">
            {((climStatus.chunk_manifest_summary as Record<string, unknown>[] | undefined) ?? []).map((row) => (
              <div
                key={`${String(row.dataset_id)}-${String(row.location_key)}`}
                className="rounded-lg border border-white/10 bg-[#0B1410] p-3"
              >
                <div className="font-medium text-[#DCE4DF] capitalize">
                  {String(row.location_key)} · {String(row.dataset_id).replace('open-meteo-', '').toUpperCase()}
                </div>
                <div className="mt-1 font-mono text-[11px] text-emerald-300">
                  Chunks: {String(row.verified_chunks)}/{String(row.total_chunks)} verified ({String(row.min_year)}–{String(row.max_year)})
                </div>
                <div className="mt-0.5 text-[11px] text-[#8BA89B]">
                  Daily rows: {Number(row.total_daily_rows ?? 0).toLocaleString()} · Avg QC: {String(row.avg_completeness_pct ?? 0)}%
                </div>
              </div>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-3 text-xs">
            <select
              aria-label="Climatology Dataset"
              value={climDataset}
              onChange={(e) => setClimDataset(e.target.value)}
              className="rounded-lg border border-white/10 bg-[#0B1410] px-3 py-1.5 text-[#DCE4DF]"
            >
              <option value="open-meteo-era5">Open-Meteo ERA5 (0.25°)</option>
              <option value="open-meteo-era5-land">Open-Meteo ERA5-Land (0.1°)</option>
            </select>
            <select
              aria-label="Climatology Location"
              value={climLocation}
              onChange={(e) => setClimLocation(e.target.value)}
              className="rounded-lg border border-white/10 bg-[#0B1410] px-3 py-1.5 text-[#DCE4DF]"
            >
              <option value="hyderabad">Hyderabad</option>
              <option value="warangal">Warangal</option>
            </select>
            <select
              aria-label="Climatology Period Type"
              value={climPeriodType}
              onChange={(e) => setClimPeriodType(e.target.value as 'seasonal' | 'monthly' | 'annual')}
              className="rounded-lg border border-white/10 bg-[#0B1410] px-3 py-1.5 text-[#DCE4DF]"
            >
              <option value="seasonal">Indian Seasons (JF, MAM, JJAS, OND)</option>
              <option value="monthly">Monthly (01–12)</option>
              <option value="annual">Annual (ANNUAL)</option>
            </select>
          </div>

          {climNormals.length > 0 && (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-white/10 text-[11px] text-[#8BA89B]">
                  <tr>
                    <th className="py-2 pr-3">Period</th>
                    <th className="py-2 pr-3">Variable</th>
                    <th className="py-2 pr-3">Normal Mean</th>
                    <th className="py-2 pr-3">Std Dev</th>
                    <th className="py-2 pr-3">P10 / P50 / P90</th>
                    <th className="py-2 pr-3">Valid Years</th>
                    <th className="py-2 pr-3">QC</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {climNormals.slice(0, 24).map((n) => (
                    <tr key={`${String(n.period_code)}-${String(n.variable)}`}>
                      <td className="py-1.5 pr-3 font-mono text-[#DCE4DF]">{String(n.period_code)}</td>
                      <td className="py-1.5 pr-3 font-mono text-[#DCE4DF]">
                        {String(n.variable)} ({String(n.unit)})
                      </td>
                      <td className="py-1.5 pr-3 font-mono text-emerald-300">
                        {n.normal_mean !== null && n.normal_mean !== undefined ? Number(n.normal_mean).toFixed(2) : '—'}
                      </td>
                      <td className="py-1.5 pr-3 font-mono text-[#8BA89B]">
                        {n.normal_std !== null && n.normal_std !== undefined ? Number(n.normal_std).toFixed(2) : '—'}
                      </td>
                      <td className="py-1.5 pr-3 font-mono text-[#8BA89B]">
                        {n.normal_p10 !== null && n.normal_p10 !== undefined
                          ? `${Number(n.normal_p10).toFixed(1)} / ${Number(n.normal_p50).toFixed(1)} / ${Number(n.normal_p90).toFixed(1)}`
                          : '—'}
                      </td>
                      <td className="py-1.5 pr-3 font-mono text-[#DCE4DF]">
                        {String(n.valid_years)}/{String(n.expected_years)} ({String(n.completeness_pct)}%)
                      </td>
                      <td className="py-1.5 pr-3">
                        <span
                          className={`rounded-full border px-2 py-0.5 text-[10px] ${
                            n.is_valid_normal
                              ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300'
                              : 'border-amber-500/40 bg-amber-500/15 text-amber-300'
                          }`}
                        >
                          {String(n.qc_flag)}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div className="rounded-lg border border-white/10 bg-[#0B1410] p-3 space-y-2">
            <div className="text-xs font-medium text-[#DCE4DF]">
              Validated 1991–2020 Anomaly Calculator (Compare Hypothetical / Observed Value vs Reanalysis Normal)
            </div>
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <input
                aria-label="Anomaly Variable"
                value={anomVariable}
                onChange={(e) => setAnomVariable(e.target.value)}
                placeholder="Variable (e.g. tp, t2m)"
                className="w-32 rounded border border-white/10 bg-[#08100C] px-2.5 py-1 font-mono text-[#DCE4DF]"
              />
              <input
                aria-label="Anomaly Period Code"
                value={anomPeriodCode}
                onChange={(e) => setAnomPeriodCode(e.target.value)}
                placeholder="Period (JJAS, 07, ANNUAL)"
                className="w-32 rounded border border-white/10 bg-[#08100C] px-2.5 py-1 font-mono text-[#DCE4DF]"
              />
              <input
                aria-label="Observed Value"
                type="number"
                step="any"
                value={anomObserved}
                onChange={(e) => setAnomObserved(e.target.value)}
                className="w-28 rounded border border-white/10 bg-[#08100C] px-2.5 py-1 font-mono text-[#DCE4DF]"
              />
              <button
                type="button"
                disabled={anomLoading}
                onClick={async () => {
                  setAnomLoading(true);
                  try {
                    const resp = await fetch('/api/climate-research/anomalies/compute', {
                      method: 'POST',
                      headers: { 'Content-Type': 'application/json' },
                      body: JSON.stringify({
                        dataset_id: climDataset,
                        location_key: climLocation,
                        variable: anomVariable,
                        period_type: climPeriodType,
                        period_code: anomPeriodCode,
                        observed_value: Number(anomObserved),
                      }),
                    });
                    if (resp.ok) {
                      setAnomResult(await resp.json());
                    }
                  } finally {
                    setAnomLoading(false);
                  }
                }}
                className="rounded bg-emerald-600/80 px-3 py-1 font-medium text-white hover:bg-emerald-500 disabled:opacity-50"
              >
                {anomLoading ? 'Computing...' : 'Compute Anomaly'}
              </button>
            </div>
            {anomResult && (
              <div className="font-mono text-[11px] text-[#DCE4DF]">
                {anomResult.eligible ? (
                  <span className="text-emerald-300">
                    Anomaly: {String(anomResult.anomaly)} {String(anomResult.unit)} · Z-score: {String(anomResult.standardized_anomaly_z)} · Departure: {String(anomResult.pct_departure)}% · Class: {String(anomResult.classification)} (Normal: {String(anomResult.normal_mean)})
                  </span>
                ) : (
                  <span className="text-amber-300">
                    Refused ({String(anomResult.status)}): {String(anomResult.reason)}
                  </span>
                )}
              </div>
            )}
          </div>
        </div>
      )}

      <div className="mv-panel rounded-xl p-5 space-y-3" aria-label="Stage 2 Climate Trends, Extremes and CMIP6 Explorer">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-white">
              Climate Trends (Theil-Sen / Mann-Kendall), ETCCDI Extremes &amp; CMIP6 SSP Explorer
            </h2>
            <p className="text-[11px] text-[#8BA89B]">
              Non-parametric trend analysis with Hamed-Rao autocorrelation adjustment, WMO ETCCDI extremes, and ESGF CMIP6 SSP discovery.
            </p>
          </div>
          <div className="flex flex-wrap gap-2 text-xs">
            <button
              type="button"
              disabled={s2Loading}
              onClick={async () => {
                setS2Loading(true);
                setS2Error(null);
                try {
                  const [tRes, eRes, pRes] = await Promise.all([
                    fetch(`/api/climate-research/trends?dataset_id=${encodeURIComponent(climDataset)}&location_key=${encodeURIComponent(climLocation)}&variable=${encodeURIComponent(anomVariable)}`).then((r) => (r.ok ? r.json() : null)),
                    fetch(`/api/climate-research/extremes?dataset_id=${encodeURIComponent(climDataset)}&location_key=${encodeURIComponent(climLocation)}`).then((r) => (r.ok ? r.json() : null)),
                    fetch('/api/cmip6/plan').then((r) => (r.ok ? r.json() : null)),
                  ]);
                  if (tRes) setTrendResult(tRes);
                  if (eRes) setExtremesResult(eRes);
                  if (pRes) setCmip6Plan(pRes);
                  if (!tRes && !eRes && !pRes) setS2Error('Unable to load Stage 2 climate analytics from API.');
                } catch (err) {
                  setS2Error(err instanceof Error ? err.message : 'Request failed');
                } finally {
                  setS2Loading(false);
                }
              }}
              className="rounded bg-emerald-600/80 px-3 py-1.5 font-medium text-white hover:bg-emerald-500 disabled:opacity-50"
            >
              {s2Loading ? 'Running...' : 'Run Trends, Extremes & CMIP6 Plan'}
            </button>
            <button
              type="button"
              disabled={s2Loading}
              onClick={async () => {
                setS2Loading(true);
                try {
                  const dRes = await fetch('/api/cmip6/discover?limit=6').then((r) => (r.ok ? r.json() : null));
                  if (dRes) setCmip6Disc(dRes);
                } finally {
                  setS2Loading(false);
                }
              }}
              className="rounded border border-white/15 bg-[#080B0A] px-3 py-1.5 font-medium text-[#DCE4DF] hover:bg-white/5 disabled:opacity-50"
            >
              Discover ESGF CMIP6
            </button>
            <a
              href={`/api/climate-research/export?dataset_id=${encodeURIComponent(climDataset)}&location_key=${encodeURIComponent(climLocation)}&variable=${encodeURIComponent(anomVariable)}&fmt=csv`}
              className="rounded border border-white/15 bg-[#080B0A] px-3 py-1.5 font-medium text-emerald-300 hover:bg-white/5"
            >
              Export CSV
            </a>
          </div>
        </div>
        {s2Error && (
          <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-200">
            {s2Error}
          </div>
        )}
        {(trendResult || extremesResult || cmip6Plan || cmip6Disc) && (
          <div className="grid gap-3 md:grid-cols-2 font-mono text-[11px] text-[#DCE4DF]">
            {trendResult && (
              <div className="rounded-lg border border-white/10 bg-[#080B0A] p-3">
                <div className="text-[#8BA89B] mb-1">Trend Summary ({climLocation} · {anomVariable})</div>
                <div>Status: {String((trendResult.trend as Record<string, unknown> | undefined)?.status ?? '—')}</div>
                <div>Theil-Sen / decade: {String((trendResult.trend as Record<string, unknown> | undefined)?.theil_sen_slope_per_decade ?? '—')}</div>
              </div>
            )}
            {extremesResult && (
              <div className="rounded-lg border border-white/10 bg-[#080B0A] p-3">
                <div className="text-[#8BA89B] mb-1">ETCCDI Extremes ({climLocation})</div>
                <div>Status: {String((extremesResult.extremes as Record<string, unknown> | undefined)?.status ?? '—')}</div>
                <div>Days analyzed: {String((extremesResult.extremes as Record<string, unknown> | undefined)?.days_total ?? 0)}</div>
              </div>
            )}
            {cmip6Plan && (
              <div className="rounded-lg border border-white/10 bg-[#080B0A] p-3">
                <div className="text-[#8BA89B] mb-1">CMIP6 India Subset Acquisition Plan</div>
                <div>Series: {String(cmip6Plan.series_count ?? '—')} · Est. Regional Subset: {String(cmip6Plan.estimated_regional_subset_mb ?? '—')} MB</div>
                <div>Global Unsubsetted: ~{String(cmip6Plan.estimated_unsubsetted_global_gb ?? '—')} GB</div>
              </div>
            )}
            {cmip6Disc && (
              <div className="rounded-lg border border-white/10 bg-[#080B0A] p-3">
                <div className="text-[#8BA89B] mb-1">ESGF Live CMIP6 Discovery</div>
                <div>Status: {String(cmip6Disc.status ?? '—')} · Matches: {String(cmip6Disc.num_found ?? 0)}</div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};
