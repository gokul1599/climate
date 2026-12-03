import React from 'react';

interface MetricCardProps {
  label: string;
  value: React.ReactNode;
  sublabel?: string;
  trend?: string;
  accent?: 'lime' | 'silver' | 'amber' | 'rose' | 'cyan' | 'emerald' | 'slate';
  icon?: React.ReactNode;
  active?: boolean;
  onClick?: () => void;
}

const ACCENT_MAP: Record<NonNullable<MetricCardProps['accent']>, string> = {
  lime: 'text-[#C7F36B]',
  silver: 'text-[#DCE4DF]',
  cyan: 'text-[#DCE4DF]',
  emerald: 'text-[#C7F36B]',
  amber: 'text-amber-300',
  rose: 'text-rose-300',
  slate: 'text-[#DCE4DF]',
};

export const MetricCard: React.FC<MetricCardProps> = ({
  label,
  value,
  sublabel,
  trend,
  accent = 'lime',
  icon,
  active = false,
  onClick,
}) => {
  const baseCls = `rounded-xl p-4 text-left transition ${
    active ? 'mv-glass-active' : 'mv-glass hover:border-[#DCE4DF]/25'
  }`;

  const inner = (
    <>
      <div className="flex items-center justify-between gap-2">
        <span className="text-[11px] font-medium text-[#AAB6AF]">{label}</span>
        {icon && (
          <span className={active ? 'text-[#C7F36B]' : 'text-[#AAB6AF]/80'}>{icon}</span>
        )}
      </div>
      <div className={`mt-2 font-display text-xl font-semibold tabular-nums tracking-tight ${ACCENT_MAP[accent]}`}>
        {value}
      </div>
      {trend && (
        <div className="mt-1 font-mono text-[10px] text-[#C7F36B]/90 tabular-nums">{trend}</div>
      )}
      {sublabel && <p className="mt-1 text-[11px] leading-snug text-[#AAB6AF]">{sublabel}</p>}
    </>
  );

  if (onClick) {
    return (
      <button
        type="button"
        onClick={onClick}
        aria-pressed={active}
        className={`w-full ${baseCls} focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#C7F36B]`}
      >
        {inner}
      </button>
    );
  }

  return <div className={baseCls}>{inner}</div>;
};
