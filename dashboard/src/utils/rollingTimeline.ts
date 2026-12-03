import { useCallback, useEffect, useMemo, useRef, useState } from 'react';

export interface RollingForecastDay {
  dayIndex: number; // 0-based rollout index (0..maxSteps-1)
  dayNumber: number; // 1-based forecast day (1..maxSteps)
  year: number;
  month: number; // 1..12
  day: number; // 1..31
  isoDate: string; // Local Gregorian YYYY-MM-DD (no UTC shift)
  shortDate: string; // e.g. "27 Nov"
  longDate: string; // e.g. "27 November"
  fullDate: string; // e.g. "27 November 2026"
  dayWithDate: string; // e.g. "Day 1 · 27 Nov"
  shortLabel: string; // e.g. "D1 · 27 Nov"
}

const SHORT_MONTHS = [
  'Jan',
  'Feb',
  'Mar',
  'Apr',
  'May',
  'Jun',
  'Jul',
  'Aug',
  'Sep',
  'Oct',
  'Nov',
  'Dec',
] as const;

const LONG_MONTHS = [
  'January',
  'February',
  'March',
  'April',
  'May',
  'June',
  'July',
  'August',
  'September',
  'October',
  'November',
  'December',
] as const;

export const MAX_OFFICIAL_ROLLOUT_STEPS = 14;

function pad2(n: number): string {
  return n < 10 ? `0${n}` : String(n);
}

/**
 * Normalizes a Date instant to 00:00:00.000 of its local calendar date.
 */
export function normalizeLocalMidnight(now: Date = new Date()): Date {
  return new Date(now.getFullYear(), now.getMonth(), now.getDate(), 0, 0, 0, 0);
}

/**
 * Returns YYYY-MM-DD in the browser's current local calendar timezone (never UTC-shifted).
 */
export function getLocalDateKey(now: Date = new Date()): string {
  return `${now.getFullYear()}-${pad2(now.getMonth() + 1)}-${pad2(now.getDate())}`;
}

/**
 * Advances a local calendar date by `offsetDays` using pure Gregorian calendar-field arithmetic
 * (constructing at local 12:00 avoids midnight DST spring-forward / fall-back instant ambiguity).
 */
export function addCalendarDays(
  anchor: Date,
  offsetDays: number,
): { year: number; month: number; day: number; localMidnight: Date } {
  const shiftedMidday = new Date(
    anchor.getFullYear(),
    anchor.getMonth(),
    anchor.getDate() + offsetDays,
    12,
    0,
    0,
    0,
  );
  const year = shiftedMidday.getFullYear();
  const month = shiftedMidday.getMonth() + 1;
  const day = shiftedMidday.getDate();
  return {
    year,
    month,
    day,
    localMidnight: new Date(year, month - 1, day, 0, 0, 0, 0),
  };
}

/**
 * Formats a calendar date in consistent readable forms ("27 Nov" / "27 November" / "27 November 2026").
 */
export function formatCalendarDate(
  year: number,
  month: number,
  day: number,
): { isoDate: string; shortDate: string; longDate: string; fullDate: string } {
  const shortMonth = SHORT_MONTHS[month - 1] ?? 'Jan';
  const longMonth = LONG_MONTHS[month - 1] ?? 'January';
  return {
    isoDate: `${year}-${pad2(month)}-${pad2(day)}`,
    shortDate: `${day} ${shortMonth}`,
    longDate: `${day} ${longMonth}`,
    fullDate: `${day} ${longMonth} ${year}`,
  };
}

/**
 * Generates consecutive local calendar forecast days anchored at Day 1 = anchor's current local date.
 * Capped safely at `MAX_OFFICIAL_ROLLOUT_STEPS` (14) per R1 contract, defaulting to 10 days.
 */
export function generateRollingForecastDates(
  anchor: Date = new Date(),
  steps = 10,
): RollingForecastDay[] {
  const safeSteps = Math.max(1, Math.min(MAX_OFFICIAL_ROLLOUT_STEPS, Math.floor(steps)));
  const midnightAnchor = normalizeLocalMidnight(anchor);

  return Array.from({ length: safeSteps }, (_, idx) => {
    const { year, month, day } = addCalendarDays(midnightAnchor, idx);
    const fmt = formatCalendarDate(year, month, day);
    const dayNumber = idx + 1;
    return {
      dayIndex: idx,
      dayNumber,
      year,
      month,
      day,
      ...fmt,
      dayWithDate: `Day ${dayNumber} · ${fmt.shortDate}`,
      shortLabel: `D${dayNumber} · ${fmt.shortDate}`,
    };
  });
}

/**
 * Resolves the date entry for a given rollout index (returns null for D0 initialization input state).
 */
export function getRollingDayForIndex(
  days: RollingForecastDay[],
  dayIdx: number,
): RollingForecastDay | null {
  if (dayIdx < 0 || !days.length) return null;
  const clamped = Math.min(dayIdx, days.length - 1);
  return days[clamped] ?? null;
}

/**
 * Formats a concise rolling horizon range such as "27 Nov – 6 Dec 2026".
 */
export function formatRollingHorizonRange(days: RollingForecastDay[]): string {
  if (!days.length) return '';
  const first = days[0];
  const last = days[days.length - 1];
  if (first.year === last.year) {
    return `${first.shortDate} – ${last.shortDate} ${last.year}`;
  }
  return `${first.shortDate} ${first.year} – ${last.shortDate} ${last.year}`;
}

/**
 * Milliseconds remaining until 50ms after the next local midnight (handles DST cleanly).
 */
export function msUntilNextLocalMidnight(now: Date = new Date()): number {
  const nextMidnight = new Date(
    now.getFullYear(),
    now.getMonth(),
    now.getDate() + 1,
    0,
    0,
    0,
    50,
  );
  return Math.max(100, nextMidnight.getTime() - now.getTime());
}

/**
 * React hook maintaining a live local-calendar 10-day rolling timeline.
 * Automatically recalculates on:
 *  - exact local midnight timeout
 *  - tab visibilitychange / window focus / pageshow (after sleep or browser throttling)
 *  - timezone shifts or clock updates detected during periodic lightweight check
 */
export function useRollingForecastDates(
  steps = 10,
  onDateRollover?: (nextKey: string, previousKey: string) => void,
): {
  anchorKey: string;
  rollingDays: RollingForecastDay[];
  horizonRangeLabel: string;
  checkAndRefreshDate: () => boolean;
} {
  const [anchorDate, setAnchorDate] = useState<Date>(() => normalizeLocalMidnight(new Date()));
  const anchorKey = getLocalDateKey(anchorDate);
  const anchorKeyRef = useRef(anchorKey);
  anchorKeyRef.current = anchorKey;

  const rolloverCbRef = useRef(onDateRollover);
  rolloverCbRef.current = onDateRollover;

  const checkAndRefreshDate = useCallback((): boolean => {
    const now = new Date();
    const nextKey = getLocalDateKey(now);
    if (nextKey !== anchorKeyRef.current) {
      const prevKey = anchorKeyRef.current;
      anchorKeyRef.current = nextKey;
      setAnchorDate(normalizeLocalMidnight(now));
      rolloverCbRef.current?.(nextKey, prevKey);
      return true;
    }
    return false;
  }, []);

  useEffect(() => {
    if (typeof window === 'undefined' || typeof document === 'undefined') return;

    let midnightTimer: number | undefined;
    const scheduleNextMidnight = () => {
      if (midnightTimer !== undefined) window.clearTimeout(midnightTimer);
      // Cap setTimeout below 24d 32-bit signed max (~2.14e9 ms) just in case
      const waitMs = Math.min(msUntilNextLocalMidnight(new Date()), 2147483000);
      midnightTimer = window.setTimeout(() => {
        checkAndRefreshDate();
        scheduleNextMidnight();
      }, waitMs);
    };

    scheduleNextMidnight();

    // Recover promptly after sleep, timer throttling, or timezone shift
    const handleWakeOrFocus = () => {
      if (document.visibilityState === 'hidden') return;
      if (checkAndRefreshDate()) {
        scheduleNextMidnight();
      }
    };

    const pollInterval = window.setInterval(() => {
      if (checkAndRefreshDate()) {
        scheduleNextMidnight();
      }
    }, 15000);

    document.addEventListener('visibilitychange', handleWakeOrFocus);
    window.addEventListener('focus', handleWakeOrFocus);
    window.addEventListener('pageshow', handleWakeOrFocus);

    return () => {
      if (midnightTimer !== undefined) window.clearTimeout(midnightTimer);
      window.clearInterval(pollInterval);
      document.removeEventListener('visibilitychange', handleWakeOrFocus);
      window.removeEventListener('focus', handleWakeOrFocus);
      window.removeEventListener('pageshow', handleWakeOrFocus);
    };
  }, [checkAndRefreshDate]);

  const rollingDays = useMemo(
    () => generateRollingForecastDates(anchorDate, steps),
    [anchorDate, steps],
  );

  const horizonRangeLabel = useMemo(
    () => formatRollingHorizonRange(rollingDays),
    [rollingDays],
  );

  return { anchorKey, rollingDays, horizonRangeLabel, checkAndRefreshDate };
}
