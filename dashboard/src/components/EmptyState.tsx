import React from 'react';
import { Inbox } from 'lucide-react';

interface EmptyStateProps {
  title: string;
  description: string;
  action?: React.ReactNode;
}

export const EmptyState: React.FC<EmptyStateProps> = ({ title, description, action }) => (
  <div className="mv-panel flex flex-col items-center justify-center rounded-xl border-dashed border-[rgba(220,228,223,0.18)] px-6 py-10 text-center">
    <div className="mb-3 rounded-full border border-[rgba(220,228,223,0.14)] bg-[rgba(220,228,223,0.06)] p-3 text-[#AAB6AF]">
      <Inbox className="h-5 w-5" aria-hidden="true" />
    </div>
    <h3 className="font-display text-sm font-semibold text-[#DCE4DF]">{title}</h3>
    <p className="mt-1 max-w-md text-xs text-[#AAB6AF]">{description}</p>
    {action && <div className="mt-4">{action}</div>}
  </div>
);
