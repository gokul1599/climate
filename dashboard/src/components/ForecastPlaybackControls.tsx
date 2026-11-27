import React, { useEffect, useId, useRef, useState } from 'react';
import { Pause, Play, SkipBack, SkipForward } from 'lucide-react';
import { PlaybackSpeed } from '../types/climate';

export const PLAYBACK_SPEEDS: PlaybackSpeed[] = [
  { label: '1×', intervalMs: 1200 },
  { label: '2×', intervalMs: 600 },
  { label: '4×', intervalMs: 300 },
];

interface ForecastPlaybackControlsProps {
  dayIdx: number; // -1 = D0 input state, 0..maxDay = D1..D10
  maxDayIdx?: number;
  allowD0?: boolean;
  onChangeDay: (d: number) => void;
  isSimulating?: boolean;
  reducedMotion?: boolean;
  compact?: boolean;
}

export const ForecastPlaybackControls: React.FC<ForecastPlaybackControlsProps> = ({
  dayIdx,
  maxDayIdx = 9,
  allowD0 = false,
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

  const dayLabel =
    dayIdx < 0
      ? 'D0 Input State (Initialization — Not a Forecast)'
      : `Forecast Day ${dayIdx + 1} of ${maxDayIdx + 1}`;

  return (
    <div
      className={`rounded-xl border border-slate-800/90 bg-slate-950/70 ${
        compact ? 'p-3' : 'p-3.5'
      } space-y-2.5`}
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
            className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-slate-700 bg-slate-900 text-slate-200 hover:bg-slate-800 disabled:opacity-40"
          >
            <SkipBack className="h-3.5 w-3.5" aria-hidden="true" />
          </button>

          <button
            type="button"
            onClick={handleTogglePlay}
            disabled={isSimulating}
            className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-cyan-500/40 bg-cyan-500/15 px-3 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/25 disabled:opacity-40"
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
            className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-slate-700 bg-slate-900 text-slate-200 hover:bg-slate-800 disabled:opacity-40"
          >
            <SkipForward className="h-3.5 w-3.5" aria-hidden="true" />
          </button>

          <div
            className="ml-1 inline-flex items-center rounded-lg border border-slate-800 bg-slate-900/90 p-0.5"
            role="group"
            aria-label="Playback speed"
          >
            {PLAYBACK_SPEEDS.map((sp) => (
              <button
                key={sp.label}
                type="button"
                onClick={() => setSpeed(sp.label)}
                aria-pressed={speed === sp.label}
                className={`rounded-md px-2 py-1 text-[11px] font-mono transition-colors ${
                  speed === sp.label
                    ? 'bg-cyan-500/25 text-cyan-200 font-semibold'
                    : 'text-slate-400 hover:text-slate-200'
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
            className={`font-semibold ${dayIdx < 0 ? 'text-amber-300' : 'text-cyan-300'}`}
          >
            {dayLabel}
          </label>
          {reducedMotion && (
            <span className="rounded border border-slate-700 px-1.5 py-0.5 text-[10px] text-slate-400">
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
        className="w-full cursor-pointer accent-cyan-400"
      />

      <div className="flex flex-wrap items-center justify-between gap-1 text-[11px] text-slate-400">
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
                ? 'border border-amber-500/50 bg-amber-500/20 text-amber-200 font-semibold'
                : 'text-amber-300/75 hover:bg-slate-800 hover:text-amber-200'
            }`}
          >
            D0 Init
          </button>
        )}
        {Array.from({ length: maxDayIdx + 1 }, (_, d) => (
          <button
            key={d}
            type="button"
            onClick={() => {
              setPlaying(false);
              onChangeDay(d);
            }}
            aria-current={dayIdx === d ? 'step' : undefined}
            className={`rounded px-1.5 py-0.5 font-mono transition-colors ${
              dayIdx === d
                ? 'border border-cyan-500/40 bg-cyan-500/20 text-cyan-200 font-semibold'
                : 'hover:bg-slate-800 hover:text-slate-200'
            }`}
          >
            D{d + 1}
          </button>
        ))}
      </div>
    </div>
  );
};
