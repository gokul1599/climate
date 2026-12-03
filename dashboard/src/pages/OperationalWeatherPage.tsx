import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  Clock,
  Cloud,
  CloudRain,
  Compass,
  Droplets,
  Gauge,
  MapPin,
  RefreshCw,
  ShieldCheck,
  Thermometer,
  Wind,
} from 'lucide-react';
import {
  Bar,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  fetchOperationalCurrentWeather,
  fetchOperationalForecast,
  fetchOperationalWarnings,
  fetchWeatherLocations,
  fetchWeatherProviders,
} from '../services/api';
import {
  NavSection,
  ProviderStatusItem,
  WeatherCurrentResponse,
  WeatherForecastBundle,
  WeatherLocationOption,
  WeatherWarningsResponse,
} from '../types/climate';
import { ErrorState } from '../components/ErrorState';
import { LoadingSkeleton } from '../components/LoadingSkeleton';
import { EmptyState } from '../components/EmptyState';

interface OperationalWeatherPageProps {
  selectedLocationKey: string;
  onChangeLocationKey: (key: string) => void;
  onNavigate?: (section: NavSection) => void;
}

const PROVIDER_FILTER_OPTIONS = [
  { value: '', label: 'Auto (Best Available Commercial NWP)' },
  { value: 'noaa-gfs', label: 'NOAA GFS 0.25° (Public Domain)' },
  { value: 'ecmwf-open-data', label: 'ECMWF Open Data (CC BY 4.0)' },
  { value: 'open-meteo', label: 'Open-Meteo Comparator (Dev/Key)' },
  { value: 'imd-india', label: 'IMD Official Portal (Requires Credentials)' },
];

function formatCompass(deg: number | null | undefined): string {
  if (deg === null || deg === undefined || Number.isNaN(deg)) return '—';
  const dirs = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'];
  const idx = Math.round(((deg % 360) + 360) % 360 / 45) % 8;
  return `${Math.round(deg)}° ${dirs[idx]}`;
}

function formatUtcAndIst(iso: string | null | undefined): string {
  if (!iso) return '—';
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return iso;
  const ist = new Intl.DateTimeFormat('en-IN', {
    timeZone: 'Asia/Kolkata',
    day: '2-digit',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(dt);
  const utc = new Intl.DateTimeFormat('en-GB', {
    timeZone: 'UTC',
    day: '2-digit',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(dt);
  return `${ist} IST (${utc} UTC)`;
}

export const OperationalWeatherPage: React.FC<OperationalWeatherPageProps> = ({
  selectedLocationKey,
  onChangeLocationKey,
  onNavigate,
}) => {
  const [locations, setLocations] = useState<WeatherLocationOption[]>([]);
  const [providerFilter, setProviderFilter] = useState<string>('');
  const [selectedModel, setSelectedModel] = useState<string>('');

  const [current, setCurrent] = useState<WeatherCurrentResponse | null>(null);
  const [forecast, setForecast] = useState<WeatherForecastBundle | null>(null);
  const [warnings, setWarnings] = useState<WeatherWarningsResponse | null>(null);
  const [providers, setProviders] = useState<ProviderStatusItem[]>([]);

  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    fetchWeatherLocations()
      .then((list) => {
        if (active) setLocations(list);
      })
      .catch(() => {
        /* fallback handled by selectedLocationKey */
      });
    return () => {
      active = false;
    };
  }, []);

  const loadOperationalData = useCallback(
    async (locKey: string, provId: string, modId: string) => {
      setLoading(true);
      setError(null);
      try {
        const [curRes, fcRes, warnRes, provRes] = await Promise.all([
          fetchOperationalCurrentWeather({
            locationKey: locKey,
            providerId: provId || undefined,
          }),
          fetchOperationalForecast({
            locationKey: locKey,
            providerId: provId || undefined,
            modelId: modId || undefined,
          }),
          fetchOperationalWarnings({ locationKey: locKey }),
          fetchWeatherProviders(),
        ]);
        setCurrent(curRes);
        setForecast(fcRes);
        setWarnings(warnRes);
        setProviders(provRes);
      } catch (e) {
        setError(
          e instanceof Error ? e.message : 'Failed to load operational weather intelligence',
        );
      } finally {
        setLoading(false);
      }
    },
    [],
  );

  useEffect(() => {
    void loadOperationalData(selectedLocationKey, providerFilter, selectedModel);
  }, [selectedLocationKey, providerFilter, selectedModel, loadOperationalData]);

  const activeProviderMeta = useMemo(() => {
    const pid = forecast?.provider_id || current?.provider_id;
    return providers.find((p) => p.provider_id === pid) ?? null;
  }, [providers, forecast, current]);

  const chartData = useMemo(
    () =>
      (forecast?.hourly_steps ?? []).map((st) => ({
        label: st.local_label.replace(' IST', ''),
        tempC: st.t2m_c,
        rainMmH: st.tp_mm_h,
        windMs: st.wind_speed_ms,
        rhPct: st.rh_pct,
      })),
    [forecast],
  );

  const curVars = current?.variables ?? {};

  return (
    <div className="space-y-5">
      {/* Header & Controls */}
      <section className="mv-glass rounded-xl p-4 sm:p-5 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <CloudRain className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
              <h2 className="font-display text-base font-semibold text-[#DCE4DF]">
                Operational Weather Intelligence (India)
              </h2>
              <span className="rounded-full border border-[#C7F36B]/35 bg-[#C7F36B]/10 px-2.5 py-0.5 text-[10px] font-medium text-[#C7F36B]">
                Live NWP · UTC Truth → IST Display
              </span>
            </div>
            <p className="mt-1 text-xs text-[#AAB6AF]">
              Real meteorological forecast cycles and station observation feeds separated strictly
              from MonsoonVerse Scenario Lab research rollouts.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {onNavigate && (
              <button
                type="button"
                onClick={() => onNavigate('trust')}
                className="inline-flex min-h-[34px] items-center gap-1.5 rounded-lg border border-[#C7F36B]/35 bg-[#C7F36B]/10 px-3 py-1.5 text-xs font-medium text-[#C7F36B] hover:bg-[#C7F36B]/20"
              >
                <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                Open Forecast Trust Center
              </button>
            )}
            <button
              type="button"
              onClick={() => void loadOperationalData(selectedLocationKey, providerFilter, selectedModel)}
              disabled={loading}
              className="inline-flex min-h-[34px] items-center gap-1.5 rounded-lg border border-[rgba(220,228,223,0.18)] bg-[#0D1210] px-3 py-1.5 text-xs font-medium text-[#DCE4DF] hover:border-[#C7F36B]/40 disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} aria-hidden="true" />
              Refresh
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div>
            <label htmlFor="op-weather-location" className="block text-[11px] font-medium text-[#AAB6AF]">
              Indian City / District Station
            </label>
            <select
              id="op-weather-location"
              value={selectedLocationKey}
              onChange={(e) => {
                setSelectedModel('');
                onChangeLocationKey(e.target.value);
              }}
              className="mt-1 w-full rounded-lg border border-[rgba(220,228,223,0.18)] bg-[#080B0A] px-3 py-2 text-xs text-[#DCE4DF]"
            >
              {locations.length > 0 ? (
                locations.map((loc) => (
                  <option key={loc.location_key} value={loc.location_key}>
                    {loc.canonical_name}, {loc.state} ({loc.lat.toFixed(2)}°N, {loc.lon.toFixed(2)}°E)
                  </option>
                ))
              ) : (
                <option value={selectedLocationKey}>{selectedLocationKey}</option>
              )}
            </select>
          </div>

          <div>
            <label htmlFor="op-weather-provider" className="block text-[11px] font-medium text-[#AAB6AF]">
              Source Provider
            </label>
            <select
              id="op-weather-provider"
              value={providerFilter}
              onChange={(e) => {
                setSelectedModel('');
                setProviderFilter(e.target.value);
              }}
              className="mt-1 w-full rounded-lg border border-[rgba(220,228,223,0.18)] bg-[#080B0A] px-3 py-2 text-xs text-[#DCE4DF]"
            >
              {PROVIDER_FILTER_OPTIONS.map((opt) => (
                <option key={opt.value || 'auto'} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="op-weather-model" className="block text-[11px] font-medium text-[#AAB6AF]">
              NWP Model Cycle
            </label>
            <select
              id="op-weather-model"
              value={selectedModel || forecast?.selected_model || ''}
              onChange={(e) => setSelectedModel(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[rgba(220,228,223,0.18)] bg-[#080B0A] px-3 py-2 text-xs text-[#DCE4DF]"
            >
              {forecast?.available_models && forecast.available_models.length > 0 ? (
                forecast.available_models.map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))
              ) : (
                <option value="">Default Available Model</option>
              )}
            </select>
          </div>
        </div>
      </section>

      {error && (
        <ErrorState
          title="Operational Weather Feed Unavailable"
          message={error}
          onRetry={() => void loadOperationalData(selectedLocationKey, providerFilter, selectedModel)}
        />
      )}

      {loading && !current && <LoadingSkeleton lines={6} />}

      {/* Current Conditions Card with Explicit Station vs Model-Estimated Honesty Badge */}
      {current && (
        <section aria-labelledby="op-current-heading" className="mv-glass rounded-xl p-4 sm:p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <MapPin className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
              <h3 id="op-current-heading" className="font-display text-sm font-semibold text-[#DCE4DF]">
                {current.location.canonical_name}, {current.location.state}
              </h3>
              <span className="font-mono text-[11px] text-[#AAB6AF]">
                {current.location.lat.toFixed(2)}°N, {current.location.lon.toFixed(2)}°E
              </span>
            </div>

            <span
              data-testid="current-classification-badge"
              className={`rounded-full border px-3 py-1 text-[11px] font-semibold ${
                current.is_observation
                  ? 'border-emerald-400/40 bg-emerald-500/15 text-emerald-300'
                  : 'border-amber-400/40 bg-amber-500/15 text-amber-200'
              }`}
            >
              {current.is_observation
                ? 'Station Observation'
                : 'Model-Estimated Current Conditions'}
            </span>
          </div>

          <p className="text-xs text-[#AAB6AF]">
            {current.classification_label} · Source: <span className="font-mono text-[#DCE4DF]">{current.provider_id}</span>
            {current.model_id ? ` (${current.model_id})` : ''}
            {current.valid_time_utc
              ? ` · Valid: ${formatUtcAndIst(current.valid_time_utc)}`
              : current.observed_at_utc
                ? ` · Observed: ${formatUtcAndIst(current.observed_at_utc)}`
                : ''}
          </p>

          {Object.keys(curVars).length > 0 ? (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
              <div className="rounded-lg border border-[rgba(220,228,223,0.12)] bg-[#080B0A]/70 p-3">
                <div className="flex items-center gap-1.5 text-[10px] uppercase tracking-wider text-[#AAB6AF]">
                  <Thermometer className="h-3.5 w-3.5 text-amber-300" aria-hidden="true" />
                  Temperature
                </div>
                <div className="mt-1 font-mono text-lg font-semibold text-[#DCE4DF]">
                  {curVars.t2m?.value !== null && curVars.t2m?.value !== undefined
                    ? `${curVars.t2m.value.toFixed(1)} °C`
                    : '—'}
                </div>
              </div>

              <div className="rounded-lg border border-[rgba(220,228,223,0.12)] bg-[#080B0A]/70 p-3">
                <div className="flex items-center gap-1.5 text-[10px] uppercase tracking-wider text-[#AAB6AF]">
                  <CloudRain className="h-3.5 w-3.5 text-[#C7F36B]" aria-hidden="true" />
                  Precipitation
                </div>
                <div className="mt-1 font-mono text-lg font-semibold text-[#C7F36B]">
                  {curVars.tp?.value !== null && curVars.tp?.value !== undefined
                    ? `${curVars.tp.value.toFixed(2)} ${curVars.tp.unit}`
                    : '—'}
                </div>
              </div>

              <div className="rounded-lg border border-[rgba(220,228,223,0.12)] bg-[#080B0A]/70 p-3">
                <div className="flex items-center gap-1.5 text-[10px] uppercase tracking-wider text-[#AAB6AF]">
                  <Droplets className="h-3.5 w-3.5 text-sky-300" aria-hidden="true" />
                  Humidity
                </div>
                <div className="mt-1 font-mono text-lg font-semibold text-[#DCE4DF]">
                  {curVars.rh?.value !== null && curVars.rh?.value !== undefined
                    ? `${Math.round(curVars.rh.value)}%`
                    : '—'}
                </div>
              </div>

              <div className="rounded-lg border border-[rgba(220,228,223,0.12)] bg-[#080B0A]/70 p-3">
                <div className="flex items-center gap-1.5 text-[10px] uppercase tracking-wider text-[#AAB6AF]">
                  <Wind className="h-3.5 w-3.5 text-[#DCE4DF]" aria-hidden="true" />
                  Wind (10m)
                </div>
                <div className="mt-1 font-mono text-sm font-semibold text-[#DCE4DF]">
                  {curVars.wind_speed?.value !== null && curVars.wind_speed?.value !== undefined
                    ? `${curVars.wind_speed.value.toFixed(1)} m/s`
                    : '—'}
                </div>
                <div className="mt-0.5 flex items-center gap-1 font-mono text-[10px] text-[#AAB6AF]">
                  <Compass className="h-3 w-3" aria-hidden="true" />
                  {formatCompass(curVars.wind_dir_deg?.value)}
                </div>
              </div>

              <div className="rounded-lg border border-[rgba(220,228,223,0.12)] bg-[#080B0A]/70 p-3">
                <div className="flex items-center gap-1.5 text-[10px] uppercase tracking-wider text-[#AAB6AF]">
                  <Gauge className="h-3.5 w-3.5 text-[#AAB6AF]" aria-hidden="true" />
                  MSLP Pressure
                </div>
                <div className="mt-1 font-mono text-lg font-semibold text-[#DCE4DF]">
                  {curVars.msl?.value !== null && curVars.msl?.value !== undefined
                    ? `${curVars.msl.value.toFixed(1)} hPa`
                    : '—'}
                </div>
              </div>

              <div className="rounded-lg border border-[rgba(220,228,223,0.12)] bg-[#080B0A]/70 p-3">
                <div className="flex items-center gap-1.5 text-[10px] uppercase tracking-wider text-[#AAB6AF]">
                  <Cloud className="h-3.5 w-3.5 text-[#AAB6AF]" aria-hidden="true" />
                  Cloud Cover
                </div>
                <div className="mt-1 font-mono text-lg font-semibold text-[#DCE4DF]">
                  {curVars.tcc?.value !== null && curVars.tcc?.value !== undefined
                    ? `${Math.round(curVars.tcc.value)}%`
                    : '—'}
                </div>
              </div>
            </div>
          ) : (
            <EmptyState
              title="No Conditions Loaded for Selected Provider"
              description={
                current.classification_label ||
                'Selected provider currently has no active observation or forecast data for this city.'
              }
            />
          )}
        </section>
      )}

      {/* Daily Summary & Hourly Trajectory */}
      {forecast && (
        <section aria-labelledby="op-forecast-heading" className="mv-glass rounded-xl p-4 sm:p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 id="op-forecast-heading" className="font-display text-sm font-semibold text-[#DCE4DF]">
                Multi-Day & Stepwise Operational Forecast
              </h3>
              <p className="mt-0.5 text-xs text-[#AAB6AF]">
                Model: <span className="font-mono text-[#DCE4DF]">{forecast.selected_model ?? 'Unavailable'}</span>
                {forecast.init_time_utc ? ` · Cycle Init: ${formatUtcAndIst(forecast.init_time_utc)}` : ''}
              </p>
            </div>
            {forecast.temporal_class && (
              <span className="rounded border border-[rgba(220,228,223,0.16)] bg-[#080B0A] px-2 py-0.5 font-mono text-[10px] uppercase text-[#AAB6AF]">
                {forecast.temporal_class}
              </span>
            )}
          </div>

          {forecast.unavailable_reason && (
            <EmptyState title="Forecast Series Unavailable" description={forecast.unavailable_reason} />
          )}

          {forecast.daily_summary.length > 0 && (
            <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 lg:grid-cols-6">
              {forecast.daily_summary.map((day) => (
                <div
                  key={day.local_date}
                  className="rounded-lg border border-[rgba(220,228,223,0.12)] bg-[#080B0A]/70 p-2.5 text-xs"
                >
                  <div className="font-mono text-[11px] font-semibold text-[#C7F36B]">
                    {day.local_date}
                  </div>
                  <div className="mt-1 font-mono text-[#DCE4DF]">
                    {day.temp_min_c !== null && day.temp_max_c !== null
                      ? `${day.temp_min_c.toFixed(1)}–${day.temp_max_c.toFixed(1)} °C`
                      : '—'}
                  </div>
                  <div className="mt-0.5 text-[11px] text-[#AAB6AF]">
                    Rain peak:{' '}
                    <span className="font-mono text-[#DCE4DF]">
                      {day.rain_max_rate_mm_h !== null ? `${day.rain_max_rate_mm_h.toFixed(2)} mm/h` : '—'}
                    </span>
                  </div>
                  <div className="text-[11px] text-[#AAB6AF]">
                    Wind max:{' '}
                    <span className="font-mono text-[#DCE4DF]">
                      {day.wind_max_ms !== null ? `${day.wind_max_ms.toFixed(1)} m/s` : '—'}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}

          {chartData.length > 0 && (
            <div className="h-64 w-full rounded-lg border border-[rgba(220,228,223,0.12)] bg-[#080B0A]/70 p-3">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(220,228,223,0.1)" />
                  <XAxis dataKey="label" stroke="#AAB6AF" fontSize={10} />
                  <YAxis yAxisId="left" stroke="#FCD34D" fontSize={10} unit="°C" />
                  <YAxis yAxisId="right" orientation="right" stroke="#C7F36B" fontSize={10} unit=" mm/h" />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#111815',
                      borderColor: 'rgba(220,228,223,0.2)',
                      color: '#DCE4DF',
                      fontSize: 11,
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Bar
                    yAxisId="right"
                    dataKey="rainMmH"
                    name="Rain Rate (mm/h)"
                    fill="#C7F36B"
                    radius={[3, 3, 0, 0]}
                  />
                  <Line
                    yAxisId="left"
                    type="monotone"
                    dataKey="tempC"
                    name="Temperature (°C)"
                    stroke="#FCD34D"
                    strokeWidth={2}
                    dot={{ r: 3 }}
                  />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          )}

          {forecast.hourly_steps.length > 0 && (
            <div className="overflow-x-auto rounded-lg border border-[rgba(220,228,223,0.12)]">
              <table className="w-full text-left text-xs text-[#DCE4DF]">
                <thead className="bg-[#080B0A] text-[10px] uppercase tracking-wider text-[#AAB6AF]">
                  <tr>
                    <th className="px-3 py-2">Valid Time (IST)</th>
                    <th className="px-3 py-2">Lead</th>
                    <th className="px-3 py-2">Temp</th>
                    <th className="px-3 py-2">Rain</th>
                    <th className="px-3 py-2">RH</th>
                    <th className="px-3 py-2">Wind</th>
                    <th className="px-3 py-2">MSLP</th>
                    <th className="px-3 py-2">Cloud</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[rgba(220,228,223,0.08)] font-mono tabular-nums">
                  {forecast.hourly_steps.map((st) => (
                    <tr key={st.valid_time_utc} className="hover:bg-[rgba(220,228,223,0.04)]">
                      <td className="px-3 py-2 text-[#DCE4DF]">{st.local_label}</td>
                      <td className="px-3 py-2 text-[#AAB6AF]">+{st.lead_hours}h</td>
                      <td className="px-3 py-2 text-amber-200">
                        {st.t2m_c !== null ? `${st.t2m_c.toFixed(1)} °C` : '—'}
                      </td>
                      <td className="px-3 py-2 text-[#C7F36B]">
                        {st.tp_mm_h !== null ? `${st.tp_mm_h.toFixed(2)} mm/h` : '—'}
                      </td>
                      <td className="px-3 py-2">{st.rh_pct !== null ? `${Math.round(st.rh_pct)}%` : '—'}</td>
                      <td className="px-3 py-2">
                        {st.wind_speed_ms !== null
                          ? `${st.wind_speed_ms.toFixed(1)} m/s (${formatCompass(st.wind_dir_deg)})`
                          : '—'}
                      </td>
                      <td className="px-3 py-2 text-[#AAB6AF]">
                        {st.msl_hpa !== null ? `${st.msl_hpa.toFixed(1)} hPa` : '—'}
                      </td>
                      <td className="px-3 py-2 text-[#AAB6AF]">
                        {st.tcc_pct !== null ? `${Math.round(st.tcc_pct)}%` : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}

      {/* Official IMD Warnings Card + Provenance / Data Freshness Footer */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <section aria-labelledby="op-warnings-heading" className="mv-glass rounded-xl p-4 space-y-2.5">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-amber-300" aria-hidden="true" />
              <h3 id="op-warnings-heading" className="font-display text-sm font-semibold text-[#DCE4DF]">
                Official Government Weather Warnings
              </h3>
            </div>
            <span className="rounded border border-amber-400/35 bg-amber-500/10 px-2 py-0.5 text-[10px] font-medium text-amber-200">
              IMD Only · Non-Fabricated
            </span>
          </div>

          {warnings && warnings.official_warnings.length > 0 ? (
            <ul className="space-y-2">
              {warnings.official_warnings.map((w) => (
                <li
                  key={w.warning_id}
                  className="rounded-lg border border-amber-400/35 bg-amber-950/25 p-3 text-xs"
                >
                  <div className="flex items-center justify-between font-semibold text-amber-200">
                    <span>{w.headline}</span>
                    <span className="uppercase">{w.severity}</span>
                  </div>
                  <p className="mt-1 text-[#DCE4DF]/90">{w.original_text}</p>
                  <div className="mt-1 font-mono text-[10px] text-[#AAB6AF]">
                    Issuer: {w.issuer} · Valid until {formatUtcAndIst(w.valid_to_utc)}
                  </div>
                </li>
              ))}
            </ul>
          ) : (
            <div className="rounded-lg border border-[rgba(220,228,223,0.12)] bg-[#080B0A]/65 p-3 text-xs text-[#AAB6AF]">
              <p className="font-medium text-[#DCE4DF]">
                {warnings?.official_source_status ??
                  'IMD live warning API unconfigured; no official warnings synthesized.'}
              </p>
              <p className="mt-1 text-[11px]">{warnings?.disclaimer}</p>
            </div>
          )}
        </section>

        <section aria-labelledby="op-freshness-heading" className="mv-glass rounded-xl p-4 space-y-2.5">
          <div className="flex items-center gap-2">
            <Clock className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
            <h3 id="op-freshness-heading" className="font-display text-sm font-semibold text-[#DCE4DF]">
              Data Freshness & License Attribution
            </h3>
          </div>
          <dl className="space-y-1.5 text-xs">
            <div className="flex justify-between gap-2">
              <dt className="text-[#AAB6AF]">Active Source</dt>
              <dd className="font-mono text-[#DCE4DF]">
                {activeProviderMeta?.display_name ?? forecast?.provider_id ?? current?.provider_id ?? '—'}
              </dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-[#AAB6AF]">License & Attribution</dt>
              <dd className="text-right text-[#DCE4DF]">
                {forecast?.provenance?.attribution ??
                  current?.provenance?.attribution ??
                  activeProviderMeta?.attribution ??
                  '—'}
              </dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-[#AAB6AF]">Spatial Resolution</dt>
              <dd className="font-mono text-[#DCE4DF]">
                {forecast?.provenance?.spatial_resolution ?? '0.25 deg'}
              </dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-[#AAB6AF]">Ingested Timestamp (UTC)</dt>
              <dd className="font-mono text-[#AAB6AF]">
                {forecast?.provenance?.ingested_at_utc ?? current?.provenance?.ingested_at_utc ?? '—'}
              </dd>
            </div>
          </dl>
        </section>
      </div>
    </div>
  );
};
