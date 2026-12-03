import React, { useMemo, useState } from 'react';
import {
  AlertTriangle,
  Compass,
  Droplets,
  Info,
  MapPin,
  MessageSquare,
  Navigation,
  Search,
  Sparkles,
  Thermometer,
  Wind,
  X,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { GridCellSelection } from '../types/climate';
import {
  buildLocationWeatherSnapshots,
  compareLocationSnapshots,
  LocationWeatherSnapshot,
  mapParsedLocations,
} from '../utils/locationGridMapper';
import { ParsedLocationQuery, parseLocationQuery } from '../utils/locationParser';
import {
  generateRollingForecastDates,
  getRollingDayForIndex,
  RollingForecastDay,
} from '../utils/rollingTimeline';

export const SAMPLE_LOCATION_QUERIES: { label: string; query: string }[] = [
  {
    label: 'Vizag context + Bengaluru location',
    query: 'It was raining in Vizag yesterday. I am currently in Bengaluru. What is the weather at my location?',
  },
  {
    label: 'Show rainfall in Vizag',
    query: 'Show rainfall in Vizag.',
  },
  {
    label: 'I live in Warangal',
    query: 'I live in Warangal. Show me the forecast.',
  },
  {
    label: 'Compare Vizag, Hyderabad & Bengaluru',
    query: 'Compare rainfall in Vizag, Hyderabad and Bengaluru.',
  },
  {
    label: 'Compare wind: Vijayawada vs Warangal',
    query: 'Compare wind conditions in Vijayawada and Warangal.',
  },
];

interface ConversationalWeatherExplorerProps {
  query: string;
  onChangeQuery: (q: string) => void;
  parsedQuery: ParsedLocationQuery | null;
  onSubmitQuery: (rawQuery: string) => void;
  onClearQuery: () => void;
  dayIdx: number;
  rollingDays?: RollingForecastDay[];
  activeState3d: number[][][] | null;
  baselineState3d?: number[][][] | null;
  modeLabel: string;
  isMultiverse: boolean;
  modelName: string | null;
  lastSimAt: string | null;
  loading: boolean;
  simError: string | null;
  selectedCell: GridCellSelection | null;
  onSelectCell: (c: GridCellSelection) => void;
  reducedMotion?: boolean;
}

function roleBadgeStyle(role: LocationWeatherSnapshot['mapping']['role']): {
  text: string;
  cls: string;
} {
  switch (role) {
    case 'user':
      return {
        text: 'Your Location',
        cls: 'border-[#C7F36B]/50 bg-[#C7F36B]/14 text-[#C7F36B]',
      };
    case 'reference':
      return {
        text: 'Reference Context',
        cls: 'border-amber-400/45 bg-amber-400/12 text-amber-200',
      };
    case 'compare':
      return {
        text: 'Comparison',
        cls: 'border-[rgba(220,228,223,0.3)] bg-[rgba(220,228,223,0.08)] text-[#DCE4DF]',
      };
    default:
      return {
        text: 'Inspected',
        cls: 'border-[rgba(220,228,223,0.25)] bg-[rgba(220,228,223,0.06)] text-[#DCE4DF]',
      };
  }
}

export const ConversationalWeatherExplorer: React.FC<ConversationalWeatherExplorerProps> = ({
  query,
  onChangeQuery,
  parsedQuery,
  onSubmitQuery,
  onClearQuery,
  dayIdx,
  rollingDays,
  activeState3d,
  baselineState3d,
  modeLabel,
  isMultiverse,
  modelName,
  lastSimAt,
  loading,
  simError,
  selectedCell,
  onSelectCell,
  reducedMotion = false,
}) => {
  const [chartMetric, setChartMetric] = useState<'tp' | 't2m' | 'wind' | 'tcwv'>('tp');

  const mappedLocations = useMemo(
    () => (parsedQuery ? mapParsedLocations(parsedQuery.locations) : []),
    [parsedQuery],
  );

  const snapshots = useMemo(
    () => buildLocationWeatherSnapshots(mappedLocations, activeState3d, baselineState3d),
    [mappedLocations, activeState3d, baselineState3d],
  );

  const comparison = useMemo(() => compareLocationSnapshots(snapshots), [snapshots]);

  const validSnapshots = useMemo(
    () => snapshots.filter((s) => s.mapping.inSupportedRegion),
    [snapshots],
  );

  const outsideSnapshots = useMemo(
    () => snapshots.filter((s) => !s.mapping.inSupportedRegion),
    [snapshots],
  );

  const chartData = useMemo(
    () =>
      validSnapshots
        .filter((s) => s.weather !== null)
        .map((s) => ({
          name: s.mapping.canonicalName,
          tp: Number(s.weather!.rainfallMmDay.toFixed(2)),
          t2m: Number(s.weather!.temperatureC.toFixed(1)),
          wind: Number(s.weather!.windSpeedMs.toFixed(2)),
          tcwv: Number(s.weather!.moistureKgM2.toFixed(1)),
        })),
    [validSnapshots],
  );

  const activeFocusChart =
    parsedQuery?.focusMetric === 't2m' ||
    parsedQuery?.focusMetric === 'wind' ||
    parsedQuery?.focusMetric === 'tcwv'
      ? parsedQuery.focusMetric
      : chartMetric;

  const activeRollingDay =
    dayIdx >= 0
      ? getRollingDayForIndex(
          rollingDays && rollingDays.length > dayIdx
            ? rollingDays
            : generateRollingForecastDates(new Date(), Math.max(10, dayIdx + 1)),
          dayIdx,
        )
      : null;

  const horizonLabel =
    dayIdx < 0
      ? 'D0 Input State'
      : activeRollingDay
        ? `Forecast Day ${dayIdx + 1} (${activeRollingDay.longDate})`
        : `Forecast Day ${dayIdx + 1}`;

  const liveAnnouncement = useMemo(() => {
    if (!parsedQuery) return '';
    if (parsedQuery.status !== 'ok' && parsedQuery.clarificationMessage) {
      return parsedQuery.clarificationMessage;
    }
    if (validSnapshots.length > 0) {
      const names = validSnapshots.map((v) => v.mapping.canonicalName).join(', ');
      return `MonsoonVerse Simulated Forecast for ${names} at ${horizonLabel} (${modeLabel}).`;
    }
    return 'Location query updated.';
  }, [parsedQuery, validSnapshots, horizonLabel, modeLabel]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onSubmitQuery(query);
  };

  return (
    <section
      aria-labelledby="location-explorer-heading"
      className="mv-glass rounded-xl p-4 sm:p-5 space-y-4"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <MessageSquare className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
            <h2 id="location-explorer-heading" className="font-display text-sm font-semibold text-[#DCE4DF] sm:text-base">
              Location-Aware Conversational Forecast Explorer
            </h2>
            <span className="rounded-full border border-[#C7F36B]/35 bg-[#C7F36B]/10 px-2 py-0.5 text-[10px] font-medium text-[#C7F36B]">
              100% Offline · No GPS / No External Geocoding
            </span>
          </div>
          <p id="location-explorer-hint" className="text-xs text-[#AAB6AF]">
            Enter an Indian city, regional comparison, or decimal coordinates. MonsoonVerse maps each location
            to its nearest 1°×1° land/coastal grid cell and reads the live simulated rollout ({horizonLabel}).
          </p>
        </div>

        <span className="rounded border border-[rgba(220,228,223,0.18)] bg-[#0D1210] px-2.5 py-1 font-mono text-[10px] font-semibold text-[#DCE4DF]">
          MonsoonVerse Simulated Forecast · {modeLabel}
        </span>
      </div>

      {/* Accessible Natural Language Input Form */}
      <form onSubmit={handleSubmit} className="space-y-2.5">
        <label htmlFor="location-explorer-input" className="block text-xs font-medium text-[#DCE4DF]">
          Location question or city comparison
        </label>
        <div className="flex flex-col gap-2 sm:flex-row">
          <div className="relative flex-1">
            <Search
              className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#AAB6AF]"
              aria-hidden="true"
            />
            <input
              id="location-explorer-input"
              type="text"
              value={query}
              onChange={(e) => onChangeQuery(e.target.value)}
              aria-describedby="location-explorer-hint"
              placeholder="Ask MonsoonVerse about a location or compare cities..."
              className="min-h-[40px] w-full rounded-lg border border-[rgba(220,228,223,0.16)] bg-[#080B0A] pl-9 pr-9 text-xs text-[#DCE4DF] placeholder:text-[#AAB6AF]/80 focus:border-[#C7F36B] focus:outline-none sm:text-sm"
            />
            {query && (
              <button
                type="button"
                onClick={onClearQuery}
                aria-label="Clear location query"
                className="absolute right-2 top-1/2 flex h-7 w-7 -translate-y-1/2 items-center justify-center rounded text-[#AAB6AF] hover:bg-[rgba(220,228,223,0.08)] hover:text-[#DCE4DF]"
              >
                <X className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            )}
          </div>
          <button
            type="submit"
            className={`inline-flex min-h-[40px] items-center justify-center gap-1.5 rounded-lg bg-[#C7F36B] px-4 py-2 text-xs font-semibold text-[#080B0A] hover:bg-[#D9FF89] ${
              reducedMotion ? '' : 'transition-colors'
            }`}
          >
            <Navigation className="h-3.5 w-3.5" aria-hidden="true" />
            Analyze Location
          </button>
        </div>

        {/* Example Query Chips */}
        <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="Sample location prompts">
          <span className="text-[11px] text-[#AAB6AF]">Try:</span>
          {SAMPLE_LOCATION_QUERIES.map((s) => (
            <button
              key={s.label}
              type="button"
              onClick={() => {
                onChangeQuery(s.query);
                onSubmitQuery(s.query);
              }}
              className="min-h-[28px] rounded-full border border-[rgba(220,228,223,0.14)] bg-[#0D1210]/90 px-2.5 py-1 text-[11px] text-[#AAB6AF] hover:border-[#C7F36B]/50 hover:text-[#C7F36B]"
            >
              {s.label}
            </button>
          ))}
        </div>
      </form>

      {/* Single Centralized Polite Live Status Region */}
      <div className="sr-only" aria-live="polite" aria-atomic="true">
        {liveAnnouncement}
      </div>

      {/* Empty state before first location submission */}
      {!parsedQuery && (
        <div className="rounded-lg border border-dashed border-[rgba(220,228,223,0.16)] bg-[#080B0A]/60 p-3.5 text-xs text-[#AAB6AF]">
          Ask about a single Indian city (e.g., <span className="text-[#DCE4DF]">&ldquo;What is the weather in Hyderabad?&rdquo;</span>),
          state your own city alongside a reference city (e.g., <span className="text-[#DCE4DF]">&ldquo;It was raining in Vizag yesterday. I am currently in Bengaluru. What is the weather at my location?&rdquo;</span>),
          or compare multiple cities at once.
        </div>
      )}

      {/* Clarification / Ambiguity / Unknown Location Handling */}
      {parsedQuery && parsedQuery.clarificationMessage && (
        <div
          role="status"
          className="rounded-lg border border-amber-500/40 bg-amber-950/25 p-3.5 text-xs text-amber-100 space-y-1.5"
        >
          <div className="flex items-center gap-2 font-semibold text-amber-200">
            <AlertTriangle className="h-4 w-4 shrink-0 text-amber-400" aria-hidden="true" />
            <span>
              {parsedQuery.status === 'needs_user_location'
                ? 'Your Location Not Specified'
                : parsedQuery.status === 'ambiguous_user_location'
                  ? 'Multiple User Locations Mentioned'
                  : parsedQuery.status === 'ambiguous_reference'
                    ? 'Location Clarification Needed'
                    : 'Location Could Not Be Mapped'}
            </span>
          </div>
          <p className="text-amber-100/90">{parsedQuery.clarificationMessage}</p>
        </div>
      )}

      {/* Scientific Honesty Disclosures (Live Weather / Historical Context / Outside Grid) */}
      {parsedQuery && (parsedQuery.asksLiveWeather || parsedQuery.mentionsHistoricalContext || outsideSnapshots.length > 0) && (
        <div className="space-y-2">
          {parsedQuery.asksLiveWeather && (
            <div className="flex items-start gap-2 rounded-lg border border-[#C7F36B]/35 bg-[#C7F36B]/10 p-2.5 text-[11px] text-[#D9FF89]">
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#C7F36B]" aria-hidden="true" />
              <span>
                <strong>Simulation Notice:</strong> MonsoonVerse does not fetch live real-time weather stations.
                Values below represent the <strong>MonsoonVerse Simulated Forecast</strong> from the active sample
                validation window.
              </span>
            </div>
          )}
          {parsedQuery.mentionsHistoricalContext && (
            <div className="flex items-start gap-2 rounded-lg border border-white/15 bg-[#0D1210]/85 p-2.5 text-[11px] text-[#AAB6AF]">
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#AAB6AF]" aria-hidden="true" />
              <span>
                <strong>Context Separation:</strong> Past weather mentioned in your prompt (such as rain yesterday) is
                treated as user-provided context only, not independently verified historical station observations.
              </span>
            </div>
          )}
          {outsideSnapshots.map((o) => (
            <div
              key={o.mapping.key}
              className="flex items-start gap-2 rounded-lg border border-rose-500/40 bg-rose-950/25 p-2.5 text-[11px] text-rose-100"
            >
              <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-rose-400" aria-hidden="true" />
              <span>{o.mapping.mappingNote}</span>
            </div>
          ))}
        </div>
      )}

      {/* Successful Interpretation + Provenance + Cards + Comparison */}
      {parsedQuery && validSnapshots.length > 0 && (
        <div className="space-y-4">
          {/* A & B: Interpretation + Simulation Metadata */}
          <div className="mv-panel grid grid-cols-1 gap-3 rounded-lg p-3 text-xs lg:grid-cols-2">
            <div className="space-y-1">
              <div className="flex items-center gap-1.5 font-semibold text-[#DCE4DF]">
                <Sparkles className="h-3.5 w-3.5 text-[#C7F36B]" aria-hidden="true" />
                <span>A. Query Interpretation</span>
              </div>
              <p className="text-[11px] text-[#AAB6AF]">
                Identified {validSnapshots.length} location{validSnapshots.length > 1 ? 's' : ''}:{' '}
                {validSnapshots.map((s, idx) => (
                  <span key={s.mapping.key}>
                    {idx > 0 ? ', ' : ''}
                    <strong className="text-[#DCE4DF]">{s.mapping.canonicalName}</strong> (
                    {s.mapping.role === 'user'
                      ? 'your location'
                      : s.mapping.role === 'reference'
                        ? 'reference context'
                        : s.mapping.role}
                    {s.mapping.correctedFrom ? `, matched from "${s.mapping.correctedFrom}"` : ''})
                  </span>
                ))}
                . Action:{' '}
                <span className="font-mono text-[#C7F36B]">
                  {parsedQuery.action === 'compare'
                    ? 'Multi-Location Comparison'
                    : parsedQuery.action === 'inspect_user'
                      ? 'User Location Forecast'
                      : 'Single Location Inspection'}
                </span>
                .
              </p>
            </div>

            <div className="space-y-1">
              <div className="flex items-center gap-1.5 font-semibold text-[#DCE4DF]">
                <Info className="h-3.5 w-3.5 text-[#C7F36B]" aria-hidden="true" />
                <span>B. MonsoonVerse Simulated Forecast Metadata</span>
              </div>
              <p className="text-[11px] text-[#AAB6AF]">
                Model: <span className="font-mono text-[#C7F36B]">{modelName ?? 'MonsoonVerse'}</span> ·{' '}
                Horizon: <span className="font-mono text-[#DCE4DF]">{horizonLabel}</span> · Mode:{' '}
                <span className="font-mono text-amber-200">{modeLabel}</span>
                {lastSimAt ? ` · Run at ${lastSimAt}` : ''}
                {' · '}Rolling calendar anchored to today from historical ERA5 sample init (not verified live weather).
              </p>
            </div>
          </div>

          {/* Loading / Failure States for Rollout Data */}
          {loading && !activeState3d && (
            <div className="rounded-lg border border-[#C7F36B]/30 bg-[#C7F36B]/10 p-3 text-xs text-[#DCE4DF]">
              Running MonsoonVerse simulation rollout. Offline geographical grid mappings are ready below; atmospheric values will populate automatically upon completion.
            </div>
          )}

          {simError && !activeState3d && (
            <div className="rounded-lg border border-rose-400/40 bg-rose-950/30 p-3 text-xs text-rose-100">
              Simulation error: {simError}. Locations are mapped to their grid cells below without fabricated weather numbers.
            </div>
          )}

          {/* C. Refined Location Cards (All 6 Physical Variables + Deltas) */}
          <div
            className={`grid grid-cols-1 gap-3 ${
              validSnapshots.length >= 3
                ? 'lg:grid-cols-3'
                : validSnapshots.length === 2
                  ? 'lg:grid-cols-2'
                  : 'lg:grid-cols-1'
            }`}
          >
            {validSnapshots.map((snap) => {
              const { mapping: m, weather: w } = snap;
              const badge = roleBadgeStyle(m.role);
              const isSelected =
                selectedCell && selectedCell.latIdx === m.latIdx && selectedCell.lonIdx === m.lonIdx;

              return (
                <article
                  key={m.key}
                  data-testid={`location-card-${m.key}`}
                  className={`rounded-xl p-3.5 space-y-3 transition ${
                    isSelected ? 'mv-glass-active' : 'mv-panel'
                  }`}
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <div className="flex flex-wrap items-center gap-1.5">
                        <MapPin className="h-3.5 w-3.5 text-[#C7F36B]" aria-hidden="true" />
                        <h3 className="font-display text-sm font-semibold text-[#DCE4DF]">{m.canonicalName}</h3>
                        <span className={`rounded-full border px-2 py-0.5 text-[10px] font-medium ${badge.cls}`}>
                          {badge.text}
                        </span>
                      </div>
                      <p className="mt-0.5 text-[11px] text-[#AAB6AF]">
                        {m.state} · Grid ({m.latIdx}, {m.lonIdx}) · Cell center {m.cellLat.toFixed(1)}°N,{' '}
                        {m.cellLon.toFixed(1)}°E (~{m.distanceKm.toFixed(0)} km, {m.confidence}, LSM{' '}
                        {(m.landSeaMask * 100).toFixed(0)}%)
                      </p>
                      {m.sharedCellWith && m.sharedCellWith.length > 0 && (
                        <p className="mt-0.5 text-[10px] text-amber-300">
                          Shares 1°×1° climate grid cell with: {m.sharedCellWith.join(', ')}
                        </p>
                      )}
                    </div>

                    <button
                      type="button"
                      onClick={() =>
                        onSelectCell({
                          latIdx: m.latIdx,
                          lonIdx: m.lonIdx,
                          lat: m.cellLat,
                          lon: m.cellLon,
                        })
                      }
                      className={`min-h-[28px] rounded-lg border px-2.5 py-1 text-[11px] font-medium transition ${
                        isSelected
                          ? 'border-[#C7F36B] bg-[#C7F36B] text-[#080B0A]'
                          : 'border-[rgba(220,228,223,0.16)] bg-[#080B0A] text-[#C7F36B] hover:border-[#C7F36B]/55'
                      }`}
                    >
                      {isSelected ? 'Selected on Map' : 'Inspect Cell'}
                    </button>
                  </div>

                  {w ? (
                    <div className="grid grid-cols-2 gap-2 text-xs sm:grid-cols-3">
                      <div className="rounded-lg border border-[rgba(220,228,223,0.1)] bg-[#080B0A]/75 p-2">
                        <div className="flex items-center gap-1 text-[10px] text-[#AAB6AF]">
                          <Thermometer className="h-3 w-3 text-amber-300" aria-hidden="true" />
                          <span>Temp (t2m)</span>
                        </div>
                        <div className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-amber-200">
                          {w.temperatureC.toFixed(1)} °C
                        </div>
                        {isMultiverse && w.deltas && (
                          <div className="font-mono text-[10px] tabular-nums text-amber-300">
                            Δ {w.deltas.temperatureC >= 0 ? '+' : ''}
                            {w.deltas.temperatureC.toFixed(2)} °C
                          </div>
                        )}
                      </div>

                      <div className="rounded-lg border border-[rgba(220,228,223,0.1)] bg-[#080B0A]/75 p-2">
                        <div className="flex items-center gap-1 text-[10px] text-[#AAB6AF]">
                          <Droplets className="h-3 w-3 text-[#C7F36B]" aria-hidden="true" />
                          <span>Rain (tp)</span>
                        </div>
                        <div className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-[#C7F36B]">
                          {w.rainfallMmDay.toFixed(2)} mm/d
                        </div>
                        {isMultiverse && w.deltas && (
                          <div className="font-mono text-[10px] tabular-nums text-[#D9FF89]">
                            Δ {w.deltas.rainfallMmDay >= 0 ? '+' : ''}
                            {w.deltas.rainfallMmDay.toFixed(2)} mm/d
                          </div>
                        )}
                      </div>

                      <div className="rounded-lg border border-[rgba(220,228,223,0.1)] bg-[#080B0A]/75 p-2">
                        <div className="flex items-center gap-1 text-[10px] text-[#AAB6AF]">
                          <Wind className="h-3 w-3 text-[#DCE4DF]" aria-hidden="true" />
                          <span>Wind</span>
                        </div>
                        <div className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-[#DCE4DF]">
                          {w.windSpeedMs.toFixed(1)} m/s
                        </div>
                        {isMultiverse && w.deltas && (
                          <div className="font-mono text-[10px] tabular-nums text-[#C7F36B]">
                            Δ {w.deltas.windSpeedMs >= 0 ? '+' : ''}
                            {w.deltas.windSpeedMs.toFixed(2)} m/s
                          </div>
                        )}
                      </div>

                      <div className="rounded-lg border border-[rgba(220,228,223,0.1)] bg-[#080B0A]/75 p-2">
                        <div className="flex items-center gap-1 text-[10px] text-[#AAB6AF]">
                          <Compass className="h-3 w-3 text-[#C7F36B]" aria-hidden="true" />
                          <span>Direction</span>
                        </div>
                        <div className="mt-0.5 font-mono text-xs font-semibold tabular-nums text-[#DCE4DF]">
                          {w.windCompassToward} ({w.windDirectionDeg.toFixed(0)}°)
                        </div>
                        <div className="font-mono text-[10px] tabular-nums text-[#AAB6AF]">
                          u:{w.u10Ms.toFixed(1)} v:{w.v10Ms.toFixed(1)}
                        </div>
                      </div>

                      <div className="rounded-lg border border-[rgba(220,228,223,0.1)] bg-[#080B0A]/75 p-2">
                        <div className="text-[10px] text-[#AAB6AF]">Moisture (tcwv)</div>
                        <div className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-[#C7F36B]">
                          {w.moistureKgM2.toFixed(1)} kg/m²
                        </div>
                        {isMultiverse && w.deltas && (
                          <div className="font-mono text-[10px] tabular-nums text-[#D9FF89]">
                            Δ {w.deltas.moistureKgM2 >= 0 ? '+' : ''}
                            {w.deltas.moistureKgM2.toFixed(2)}
                          </div>
                        )}
                      </div>

                      <div className="rounded-lg border border-[rgba(220,228,223,0.1)] bg-[#080B0A]/75 p-2">
                        <div className="text-[10px] text-[#AAB6AF]">Pressure (msl)</div>
                        <div className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-[#DCE4DF]">
                          {w.pressureHpa.toFixed(1)} hPa
                        </div>
                        {isMultiverse && w.deltas && (
                          <div className="font-mono text-[10px] tabular-nums text-[#AAB6AF]">
                            Δ {w.deltas.pressureHpa >= 0 ? '+' : ''}
                            {w.deltas.pressureHpa.toFixed(2)}
                          </div>
                        )}
                      </div>
                    </div>
                  ) : (
                    <p className="text-[11px] text-[#AAB6AF]">
                      Simulation grid state is not loaded yet for this forecast horizon.
                    </p>
                  )}

                  <p className="text-[10px] text-[#AAB6AF]">{m.mappingNote}</p>
                </article>
              );
            })}
          </div>

          {/* D. Multi-Location Comparison Summary, Table & Chart */}
          {comparison && chartData.length >= 2 && (
            <div className="mv-panel space-y-4 rounded-xl p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="font-display text-xs font-semibold text-[#DCE4DF] sm:text-sm">
                  D. Multi-Location Simulated Comparison ({horizonLabel} · {modeLabel})
                </h3>
                <div className="inline-flex rounded-lg border border-[rgba(220,228,223,0.14)] bg-[#080B0A] p-0.5 text-[11px]">
                  {(
                    [
                      ['tp', 'Rain (mm/d)'],
                      ['t2m', 'Temp (°C)'],
                      ['wind', 'Wind (m/s)'],
                      ['tcwv', 'Moisture (kg/m²)'],
                    ] as const
                  ).map(([k, lbl]) => (
                    <button
                      key={k}
                      type="button"
                      onClick={() => setChartMetric(k)}
                      className={`min-h-[24px] rounded px-2 py-0.5 ${
                        activeFocusChart === k
                          ? 'bg-[#C7F36B]/20 font-medium text-[#C7F36B]'
                          : 'text-[#AAB6AF] hover:text-[#DCE4DF]'
                      }`}
                    >
                      {lbl}
                    </button>
                  ))}
                </div>
              </div>

              <ul className="space-y-1 text-xs text-[#DCE4DF]/90 list-disc pl-4">
                {comparison.highlights.map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>

              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                <div className="overflow-x-auto rounded-lg border border-[rgba(220,228,223,0.12)]">
                  <table className="w-full text-left text-[11px] text-[#DCE4DF]">
                    <caption className="sr-only">
                      Simulated forecast values across queried locations for {horizonLabel}
                    </caption>
                    <thead className="bg-[#080B0A] text-[10px] uppercase tracking-wide text-[#AAB6AF]">
                      <tr>
                        <th scope="col" className="px-2.5 py-2">Location</th>
                        <th scope="col" className="px-2.5 py-2">Temp (°C)</th>
                        <th scope="col" className="px-2.5 py-2">Rain (mm/d)</th>
                        <th scope="col" className="px-2.5 py-2">Wind (m/s)</th>
                        <th scope="col" className="px-2.5 py-2">TCWV (kg/m²)</th>
                        <th scope="col" className="px-2.5 py-2">MSL (hPa)</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[rgba(220,228,223,0.1)] font-mono tabular-nums">
                      {validSnapshots.map((s) =>
                        s.weather ? (
                          <tr key={s.mapping.key} className="hover:bg-[rgba(220,228,223,0.04)]">
                            <th scope="row" className="px-2.5 py-2 font-sans font-medium text-[#DCE4DF]">
                              {s.mapping.canonicalName}
                            </th>
                            <td className="px-2.5 py-2 text-amber-200">{s.weather.temperatureC.toFixed(1)}</td>
                            <td className="px-2.5 py-2 text-[#C7F36B]">{s.weather.rainfallMmDay.toFixed(2)}</td>
                            <td className="px-2.5 py-2 text-[#DCE4DF]">
                              {s.weather.windSpeedMs.toFixed(1)} {s.weather.windCompassToward}
                            </td>
                            <td className="px-2.5 py-2 text-[#C7F36B]">{s.weather.moistureKgM2.toFixed(1)}</td>
                            <td className="px-2.5 py-2 text-[#AAB6AF]">{s.weather.pressureHpa.toFixed(1)}</td>
                          </tr>
                        ) : null,
                      )}
                    </tbody>
                  </table>
                </div>

                <div className="h-52 w-full rounded-lg border border-[rgba(220,228,223,0.12)] bg-[#080B0A]/65 p-2">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={chartData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(220,228,223,0.12)" />
                      <XAxis dataKey="name" stroke="#AAB6AF" fontSize={11} />
                      <YAxis stroke="#AAB6AF" fontSize={11} />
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
                        dataKey={activeFocusChart}
                        name={
                          activeFocusChart === 'tp'
                            ? 'Simulated Rainfall (mm/day)'
                            : activeFocusChart === 't2m'
                              ? 'Simulated Temp (°C)'
                              : activeFocusChart === 'wind'
                                ? 'Simulated Wind (m/s)'
                                : 'Simulated Moisture (kg/m²)'
                        }
                        fill="#C7F36B"
                        radius={[4, 4, 0, 0]}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </section>
  );
};
