import React, { useEffect, useRef, useState } from 'react';

interface AnimatedNumberProps {
  value: number;
  decimals?: number;
  suffix?: string;
  prefix?: string;
  reducedMotion?: boolean;
  durationMs?: number;
}

export const AnimatedNumber: React.FC<AnimatedNumberProps> = ({
  value,
  decimals = 1,
  suffix = '',
  prefix = '',
  reducedMotion = false,
  durationMs = 260,
}) => {
  const [display, setDisplay] = useState<number>(value);
  const prevRef = useRef<number>(value);

  useEffect(() => {
    if (reducedMotion || !Number.isFinite(value) || !Number.isFinite(prevRef.current)) {
      prevRef.current = value;
      setDisplay(value);
      return;
    }

    const startVal = prevRef.current;
    const diff = value - startVal;
    if (Math.abs(diff) < 1e-6) {
      setDisplay(value);
      return;
    }

    let rafId = 0;
    const t0 = performance.now();
    const tick = (now: number) => {
      const progress = Math.min(1, (now - t0) / durationMs);
      const eased = 1 - Math.pow(1 - progress, 3);
      setDisplay(startVal + diff * eased);
      if (progress < 1) {
        rafId = requestAnimationFrame(tick);
      } else {
        prevRef.current = value;
        setDisplay(value);
      }
    };
    rafId = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(rafId);
  }, [value, reducedMotion, durationMs]);

  return (
    <span className="tabular-nums">
      {prefix}
      {Number.isFinite(display) ? display.toFixed(decimals) : '—'}
      {suffix}
    </span>
  );
};
