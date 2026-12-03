import React from 'react';

export type StatusKind = 'operational' | 'degraded' | 'offline' | 'untested';

interface StatusIndicatorProps {
  label: string;
  status: StatusKind;
  detail?: string;
}

const STYLES: Record<StatusKind, { bg: string; dot: string; text: string }> = {
  operational: {
    bg: 'border-[#C7F36B]/35 bg-[#C7F36B]/10',
    dot: 'bg-[#C7F36B]',
    text: 'text-[#C7F36B]',
  },
  degraded: {
    bg: 'border-amber-400/35 bg-amber-400/10',
    dot: 'bg-amber-300',
    text: 'text-amber-200',
  },
  offline: {
    bg: 'border-rose-400/35 bg-rose-400/10',
    dot: 'bg-rose-400',
    text: 'text-rose-200',
  },
  untested: {
    bg: 'border-[rgba(220,228,223,0.16)] bg-[rgba(220,228,223,0.05)]',
    dot: 'bg-[#AAB6AF]',
    text: 'text-[#AAB6AF]',
  },
};

export const StatusIndicator: React.FC<StatusIndicatorProps> = ({ label, status, detail }) => {
  const s = STYLES[status];
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium ${s.bg} ${s.text}`}
      title={detail}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${s.dot}`} aria-hidden="true" />
      <span>{label}</span>
      {detail && <span className="hidden text-[#DCE4DF]/80 sm:inline">· {detail}</span>}
    </span>
  );
};
