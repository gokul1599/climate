import React from 'react';
import { AlertCircle, CheckCircle2, FlaskConical, Info, X } from 'lucide-react';
import { SimulationNotification } from '../types/climate';

interface NotificationToastProps {
  notification: SimulationNotification | null;
  onDismiss: () => void;
  onOpenComparison?: () => void;
}

export const NotificationToast: React.FC<NotificationToastProps> = ({
  notification,
  onDismiss,
  onOpenComparison,
}) => {
  return (
    <div
      role="region"
      aria-label="Simulation Notifications"
      className="pointer-events-none fixed bottom-4 right-4 z-40 flex max-w-sm flex-col gap-2 sm:right-6"
    >
      {/* Screen-reader polite status announcement (always mounted for consistent AT discovery) */}
      <div className="sr-only" aria-live="polite" aria-atomic="true">
        {notification ? `${notification.title}. ${notification.detail}` : ''}
      </div>

      {notification && (
        <div
          className={`pointer-events-auto rounded-xl border p-3.5 shadow-2xl backdrop-blur-md transition-opacity ${
            notification.kind === 'success'
              ? 'border-emerald-500/45 bg-[#0a1929]/95 text-emerald-100'
              : notification.kind === 'error'
              ? 'border-rose-500/50 bg-[#1f0d18]/95 text-rose-100'
              : 'border-cyan-500/45 bg-[#0b172a]/95 text-cyan-100'
          }`}
        >
          <div className="flex items-start gap-2.5">
            {notification.kind === 'success' ? (
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" aria-hidden="true" />
            ) : notification.kind === 'error' ? (
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" aria-hidden="true" />
            ) : (
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-cyan-400" aria-hidden="true" />
            )}

            <div className="min-w-0 flex-1 text-xs">
              <div className="font-semibold text-white">{notification.title}</div>
              <p className="mt-0.5 text-[11px] leading-relaxed text-slate-300">
                {notification.detail}
              </p>
              {notification.kind === 'success' && onOpenComparison && (
                <button
                  type="button"
                  onClick={onOpenComparison}
                  className="mt-2 inline-flex items-center gap-1 rounded-md border border-cyan-500/40 bg-cyan-500/15 px-2.5 py-1 text-[11px] font-medium text-cyan-200 hover:bg-cyan-500/25"
                >
                  <FlaskConical className="h-3 w-3" aria-hidden="true" />
                  View Scenario Comparison
                </button>
              )}
            </div>

            <button
              type="button"
              onClick={onDismiss}
              aria-label="Close notification"
              className="rounded-md p-1 text-slate-400 hover:bg-slate-800 hover:text-white"
            >
              <X className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
