import React, { useEffect, useId, useRef, useState } from 'react';
import { Pause, Play, SkipBack, SkipForward } from 'lucide-react';
import { PlaybackSpeed } from '../types/climate';
import {
  generateRollingForecastDates,
  RollingForecastDay,
} from '../utils/rollingTimeline';

export const PLAYBACK_SPEEDS: PlaybackSpeed[] = [
  { label: '1×', intervalMs: 1200 },
  { label: '2×', intervalMs: 600 },
  { label: '4×', intervalMs: 300 },
];

interface ForecastPlaybackControlsProps {
  dayIdx: number; // -1 = D0 input state, 0..maxDay = D1..D10
  maxDayIdx?: number;
  allowD0?: boolean;
  rollingDays?: RollingForecastDay[];
  onChangeDay: (d: number) => void;
  isSimulating?: boolean;
  reducedMotion?: boolean;
  compact?: boolean;
}

export const ForecastPlaybackControls: React.FC<ForecastPlaybackControlsProps> = ({
  dayIdx,
  maxDayIdx = 9,
  allowD0 = false,
  rollingDays,
  onChangeDay,
  isSimulating = false,
  reducedMotion = false,
  compact = false,
}) => {
  const sliderId = useId();
  const minIdx = allowD0 ? -1 : 0;
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState<PlaybackSpeed['label']>('1×');
  const dayRef = useRef(dayIdx);
  dayRef.current = dayIdx;

  // Automatically pause if a new backend simulation begins
  useEffect(() => {
    if (isSimulating && playing) {
      setPlaying(false);
    }
  }, [isSimulating, playing]);

  // Also pause if user drops below D0 or goes past end externally
  useEffect(() => {
    if (playing && dayIdx >= maxDayIdx) {
      setPlaying(false);
    }
  }, [dayIdx, maxDayIdx, playing]);

  // Single managed interval advancing exactly +1 day until D10, then stopping
  useEffect(() => {
    if (!playing || isSimulating) return;
    const baseMs = PLAYBACK_SPEEDS.find((s) => s.label === speed)?.intervalMs ?? 1200;
    const effectiveMs = reducedMotion ? Math.max(baseMs, 1500) : baseMs;

    const timer = window.setInterval(() => {
      const next = dayRef.current + 1;
      if (next > maxDayIdx) {
        setPlaying(false);
        return;
      }
      onChangeDay(next);
      if (next >= maxDayIdx) {
        setPlaying(false);
      }
    }, effectiveMs);

    return () => {
      window.clearInterval(timer);
    };
  }, [playing, isSimulating, speed, maxDayIdx, onChangeDay, reducedMotion]);

  const handleTogglePlay = () => {
    if (isSimulating) return;
    if (!playing) {
      // If currently sitting at D10, rewind to D1 before playing cleanly
      if (dayIdx >= maxDayIdx) {
        onChangeDay(0);
      } else if (dayIdx < 0) {
        onChangeDay(0);
      }
      setPlaying(true);
    } else {
      setPlaying(false);
    }
  };

  const handlePrev = () => {
    setPlaying(false);
    onChangeDay(Math.max(minIdx, dayIdx - 1));
  };

  const handleNext = () => {
    setPlaying(false);
    onChangeDay(Math.min(maxDayIdx, dayIdx + 1));
  };

  const effectiveDays =
    rollingDays && rollingDays.length >= maxDayIdx + 1
      ? rollingDays
      : generateRollingForecastDates(new Date(), maxDayIdx + 1);
  const activeDay = dayIdx >= 0 ? effectiveDays[dayIdx] : undefined;

  const dayLabel =
    dayIdx < 0
      ? 'D0 Input State (Initialization — Not a Forecast)'
      : activeDay
        ? `Forecast Day ${dayIdx + 1} of ${maxDayIdx + 1} · ${activeDay.longDate}`
        : `Forecast Day ${dayIdx + 1} of ${maxDayIdx + 1}`;

  return (
    <div
      className={`mv-glass rounded-xl ${compact ? 'p-3' : 'p-3.5'} space-y-2.5`}
      role="group"
      aria-label="Forecast timeline playback controls"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={handlePrev}
            disabled={dayIdx <= minIdx || isSimulating}
            aria-label="Previous day"
            className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-[rgba(220,228,223,0.16)] bg-[#111815] text-[#DCE4DF] hover:border-[#C7F36B]/45 hover:bg-[rgba(220,228,223,0.08)] disabled:opacity-40"
          >
            <SkipBack className="h-3.5 w-3.5" aria-hidden="true" />
          </button>

          <button
            type="button"
            onClick={handleTogglePlay}
            disabled={isSimulating}
            className={`inline-flex h-8 items-center gap-1.5 rounded-lg border px-3 text-xs font-semibold transition-colors disabled:opacity-40 ${
              playing
                ? 'border-[#C7F36B] bg-[#C7F36B] text-[#080B0A]'
                : 'border-[#C7F36B]/45 bg-[#C7F36B]/14 text-[#C7F36B] hover:bg-[#C7F36B]/24'
            }`}
          >
            {playing ? (
              <>
                <Pause className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Pause</span>
              </>
            ) : (
              <>
                <Play className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Play</span>
              </>
            )}
          </button>

          <button
            type="button"
            onClick={handleNext}
            disabled={dayIdx >= maxDayIdx || isSimulating}
            aria-label="Next day"
            className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-[rgba(220,228,223,0.16)] bg-[#111815] text-[#DCE4DF] hover:border-[#C7F36B]/45 hover:bg-[rgba(220,228,223,0.08)] disabled:opacity-40"
          >
            <SkipForward className="h-3.5 w-3.5" aria-hidden="true" />
          </button>

          <div
            className="ml-1 inline-flex items-center rounded-lg border border-[rgba(220,228,223,0.14)] bg-[#080B0A] p-0.5"
            role="group"
            aria-label="Playback speed"
          >
            {PLAYBACK_SPEEDS.map((sp) => (
              <button
                key={sp.label}
                type="button"
                onClick={() => setSpeed(sp.label)}
                aria-pressed={speed === sp.label}
                className={`rounded-md px-2 py-1 font-mono text-[11px] transition-colors ${
                  speed === sp.label
                    ? 'bg-[#C7F36B]/20 font-semibold text-[#C7F36B]'
                    : 'text-[#AAB6AF] hover:text-[#DCE4DF]'
                }`}
              >
                {sp.label}
              </button>
            ))}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <label
            htmlFor={sliderId}
            className={`font-semibold tabular-nums ${
              dayIdx < 0 ? 'text-amber-300' : 'text-[#C7F36B]'
            }`}
          >
            {dayLabel}
          </label>
          {reducedMotion && (
            <span className="rounded border border-[rgba(220,228,223,0.16)] px-1.5 py-0.5 text-[10px] text-[#AAB6AF]">
              Reduced motion
            </span>
          )}
        </div>
      </div>

      <input
        id={sliderId}
        type="range"
        min={minIdx}
        max={maxDayIdx}
        step={1}
        value={dayIdx}
        aria-valuetext={dayLabel}
        onChange={(e) => {
          setPlaying(false);
          onChangeDay(Number(e.target.value));
        }}
        className="w-full cursor-pointer accent-[#C7F36B]"
      />

      <div className="flex flex-wrap items-center justify-between gap-1 text-[11px] text-[#AAB6AF]">
        {allowD0 && (
          <button
            type="button"
            onClick={() => {
              setPlaying(false);
              onChangeDay(-1);
            }}
            aria-current={dayIdx === -1 ? 'step' : undefined}
            title="Latest input state (init_states[-1]), not a model prediction"
            className={`rounded px-1.5 py-0.5 font-mono transition-colors ${
              dayIdx === -1
                ? 'border border-amber-400/50 bg-amber-400/18 font-semibold text-amber-200'
                : 'text-amber-300/80 hover:bg-[rgba(220,228,223,0.07)] hover:text-amber-200'
            }`}
          >
            D0 Init
          </button>
        )}
        {Array.from({ length: maxDayIdx + 1 }, (_, d) => {
          const dayObj = effectiveDays[d];
          return (
            <button
              key={d}
              type="button"
              onClick={() => {
                setPlaying(false);
                onChangeDay(d);
              }}
              aria-current={dayIdx === d ? 'step' : undefined}
              aria-label={dayObj ? dayObj.dayWithDate : `Day ${d + 1}`}
              title={dayObj ? `${dayObj.dayWithDate} (${dayObj.isoDate})` : `Day ${d + 1}`}
              className={`flex flex-col items-center rounded px-1.5 py-1 font-mono leading-tight transition-colors ${
                dayIdx === d
                  ? 'border border-[#C7F36B]/50 bg-[#C7F36B]/18 font-semibold text-[#C7F36B]'
                  : 'hover:bg-[rgba(220,228,223,0.07)] hover:text-[#DCE4DF]'
              }`}
            >
              <span>D{d + 1}</span>
              {dayObj && (
                <span className="text-[9px] font-normal opacity-80 whitespace-nowrap">
                  {dayObj.shortDate}
                </span>
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
};
