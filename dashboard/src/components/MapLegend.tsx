import React from 'react';
import { PaletteKind } from '../types/climate';

export function samplePaletteColor(t: number, palette: PaletteKind): string {
  const c = Math.max(0, Math.min(1, t));
  if (palette === 'diverging') {
    // Symmetric diverging: cool cobalt (#4F9EFF) <-> dark ink neutral (#161D1A) <-> warm coral-amber (#F27D42)
    if (c < 0.5) {
      const u = c * 2;
      return `rgb(${Math.round(79 + u * (22 - 79))},${Math.round(158 + u * (29 - 158))},${Math.round(
        255 + u * (26 - 255),
      )})`;
    }
    const u = (c - 0.5) * 2;
    return `rgb(${Math.round(22 + u * (242 - 22))},${Math.round(29 + u * (125 - 29))},${Math.round(
      26 + u * (66 - 26),
    )})`;
  }
  if (palette === 'thermal') {
    // Cool midnight navy -> teal -> warm amber -> ember coral
    if (c < 0.35) {
      const u = c / 0.35;
      return `rgb(${Math.round(16 + u * 16)},${Math.round(36 + u * 70)},${Math.round(54 + u * 66)})`;
    }
    if (c < 0.7) {
      const u = (c - 0.35) / 0.35;
      return `rgb(${Math.round(32 + u * 180)},${Math.round(106 + u * 55)},${Math.round(120 - u * 49)})`;
    }
    const u = (c - 0.7) / 0.3;
    return `rgb(${Math.round(212 + u * 17)},${Math.round(161 - u * 70)},${Math.round(71 - u * 11)})`;
  }
  if (palette === 'precip') {
    // Hydrometeorological sequential: slate charcoal -> deep teal -> cobalt azure -> luminous cyan
    if (c < 0.33) {
      const u = c / 0.33;
      return `rgb(${Math.round(14 + u * 4)},${Math.round(23 + u * 59)},${Math.round(25 + u * 75)})`;
    }
    if (c < 0.68) {
      const u = (c - 0.33) / 0.35;
      return `rgb(${Math.round(18 + u * 16)},${Math.round(82 + u * 64)},${Math.round(100 + u * 79)})`;
    }
    const u = (c - 0.68) / 0.32;
    return `rgb(${Math.round(34 + u * 80)},${Math.round(146 + u * 82)},${Math.round(179 + u * 69)})`;
  }
  if (palette === 'wind') {
    // Kinetic airflow speed: deep obsidian-indigo -> steel blue -> teal -> warm jet-stream gold
    if (c < 0.4) {
      const u = c / 0.4;
      return `rgb(${Math.round(17 + u * 38)},${Math.round(23 + u * 63)},${Math.round(38 + u * 92)})`;
    }
    if (c < 0.75) {
      const u = (c - 0.4) / 0.35;
      return `rgb(${Math.round(55 + u * 29)},${Math.round(86 + u * 95)},${Math.round(130 + u * 39)})`;
    }
    const u = (c - 0.75) / 0.25;
    return `rgb(${Math.round(84 + u * 156)},${Math.round(181 + u * 37)},${Math.round(169 - u * 57)})`;
  }
  if (palette === 'pressure') {
    // Isobaric pressure: deep steel-indigo -> cool slate -> silver mist -> pearl silverglass
    if (c < 0.5) {
      const u = c * 2;
      return `rgb(${Math.round(20 + u * 41)},${Math.round(25 + u * 55)},${Math.round(35 + u * 75)})`;
    }
    const u = (c - 0.5) * 2;
    return `rgb(${Math.round(61 + u * 168)},${Math.round(80 + u * 156)},${Math.round(110 + u * 122)})`;
  }
  // moisture (tcwv): arid slate -> deep emerald-teal -> jade -> seafoam
  if (c < 0.45) {
    const u = c / 0.45;
    return `rgb(${Math.round(19 + u * 12)},${Math.round(26 + u * 70)},${Math.round(23 + u * 59)})`;
  }
  if (c < 0.78) {
    const u = (c - 0.45) / 0.33;
    return `rgb(${Math.round(31 + u * 17)},${Math.round(96 + u * 72)},${Math.round(82 + u * 44)})`;
  }
  const u = (c - 0.78) / 0.22;
  return `rgb(${Math.round(48 + u * 103)},${Math.round(168 + u * 72)},${Math.round(126 + u * 75)})`;
}

interface MapLegendProps {
  minVal: number;
  meanVal?: number;
  maxVal: number;
  unit: string;
  digits?: number;
  palette: PaletteKind;
  scaleLabel?: string;
}

export const MapLegend: React.FC<MapLegendProps> = ({
  minVal,
  meanVal,
  maxVal,
  unit,
  digits = 2,
  palette,
  scaleLabel,
}) => {
  const stops = [0, 0.25, 0.5, 0.75, 1].map((t) => samplePaletteColor(t, palette));
  const midVal = (minVal + maxVal) / 2;

  return (
    <div className="mt-2.5 space-y-1.5">
      <div
        className="h-2.5 w-full rounded-full border border-[rgba(220,228,223,0.16)]"
        style={{ background: `linear-gradient(to right, ${stops.join(', ')})` }}
        aria-hidden="true"
      />
      <div className="flex flex-wrap items-center justify-between gap-2 font-mono text-[10px] tabular-nums text-[#AAB6AF]">
        <span>
          Min {minVal.toFixed(digits)} {unit}
        </span>
        <span className="text-[#DCE4DF]">
          {meanVal !== undefined ? `Mean ${meanVal.toFixed(digits)}` : `Mid ${midVal.toFixed(digits)}`} {unit}
        </span>
        <span>
          Max {maxVal.toFixed(digits)} {unit}
        </span>
      </div>
      {scaleLabel && <div className="text-[10px] text-[#9EB0A6]">{scaleLabel}</div>}
    </div>
  );
};
