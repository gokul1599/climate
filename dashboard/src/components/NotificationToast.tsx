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
      <div className="sr-only" aria-live="polite" aria-atomic="true">
        {notification ? `${notification.title}. ${notification.detail}` : ''}
      </div>

      {notification && (
        <div
          className={`pointer-events-auto rounded-xl border p-3.5 shadow-2xl backdrop-blur-md transition-opacity ${
            notification.kind === 'success'
              ? 'border-[#C7F36B]/45 bg-[#0D1210]/95 text-[#DCE4DF]'
              : notification.kind === 'error'
              ? 'border-rose-400/45 bg-[#1B0E12]/95 text-rose-100'
              : 'border-[rgba(220,228,223,0.22)] bg-[#111815]/95 text-[#DCE4DF]'
          }`}
        >
          <div className="flex items-start gap-2.5">
            {notification.kind === 'success' ? (
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#C7F36B]" aria-hidden="true" />
            ) : notification.kind === 'error' ? (
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-300" aria-hidden="true" />
            ) : (
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#DCE4DF]" aria-hidden="true" />
            )}

            <div className="min-w-0 flex-1 text-xs">
              <div className="font-semibold text-[#DCE4DF]">{notification.title}</div>
              <p className="mt-0.5 text-[11px] leading-relaxed text-[#AAB6AF]">
                {notification.detail}
              </p>
              {notification.kind === 'success' && onOpenComparison && (
                <button
                  type="button"
                  onClick={onOpenComparison}
                  className="mt-2 inline-flex min-h-[28px] items-center gap-1 rounded-md border border-[#C7F36B]/40 bg-[#C7F36B]/12 px-2.5 py-1 text-[11px] font-medium text-[#C7F36B] hover:bg-[#C7F36B]/22"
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
              className="rounded-md p-1.5 text-[#AAB6AF] hover:bg-[rgba(220,228,223,0.08)] hover:text-[#DCE4DF]"
            >
              <X className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
