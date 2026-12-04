import React from 'react';
import { API_BASE } from '../services/api';
import { AppSettings } from '../types/climate';

interface SettingsPageProps {
  settings: AppSettings;
  onChangeSettings: (next: AppSettings) => void;
}

export const SettingsPage: React.FC<SettingsPageProps> = ({ settings, onChangeSettings }) => {
  return (
    <div className="max-w-3xl space-y-6">
      <section className="mv-glass rounded-xl p-5 space-y-4">
        <h2 className="font-display text-sm font-semibold text-[#DCE4DF]">
          Visualization &amp; Accessibility Preferences
        </h2>

        {(
          [
            [
              'showGeoOverlay',
              'Show Reference Coastline Overlay',
              'Display DataMeet (CC BY 4.0) India state/UT borders & Natural Earth Sri Lanka context over the 1°×1° grid.',
            ],
            [
              'showGridLines',
              'Show 1°×1° Cell Borders',
              'Draw subtle cell borders to highlight individual grid cells on 2D maps.',
            ],
            [
              'reducedMotion',
              'Reduced Motion Mode',
              'Disable page entrance transitions, layer cross-fades, number animations, and spinner motion.',
            ],
            [
              'autoSaveToNeon',
              'Auto-Save Completed Runs to Neon',
              'Automatically persist lightweight regional summaries after each live simulation when Neon is online.',
            ],
          ] as const
        ).map(([key, title, desc]) => (
          <label
            key={key}
            className="flex cursor-pointer items-start justify-between gap-4 rounded-lg border border-[rgba(220,228,223,0.14)] bg-[#0D1210]/75 p-3.5 transition-colors hover:border-[#C7F36B]/40"
          >
            <div>
              <div className="text-xs font-medium text-[#DCE4DF]">{title}</div>
              <div className="mt-0.5 text-[11px] text-[#AAB6AF]">{desc}</div>
            </div>
            <input
              type="checkbox"
              checked={settings[key]}
              onChange={(e) => onChangeSettings({ ...settings, [key]: e.target.checked })}
              className="mt-1 h-4 w-4 accent-[#C7F36B]"
            />
          </label>
        ))}
      </section>

      <section className="mv-glass rounded-xl p-5 space-y-2 text-xs">
        <h2 className="font-display text-sm font-semibold text-[#DCE4DF]">
          Backend Connection Context
        </h2>
        <div className="rounded-lg border border-[rgba(220,228,223,0.12)] bg-[#080B0A] p-3 font-mono text-[11px] text-[#C7F36B]">
          API_BASE = {API_BASE || '(relative Vite proxy → http://127.0.0.1:8000)'}
        </div>
        <p className="text-[11px] text-[#AAB6AF]">
          Physical units (K, mm/day, m/s, Pa, kg/m²) are locked to the R1 API contract and never
          altered in frontend bundles. Database credentials remain strictly backend-only.
        </p>
      </section>
    </div>
  );
};
