import React from 'react';
import { BookOpen, Cpu, Database, Layers, ShieldAlert } from 'lucide-react';
import { EvaluationBundle } from '../types/climate';
import { DISPLAY_LAYERS } from '../utils/climateDisplay';

interface DataMethodologyPageProps {
  evaluation: EvaluationBundle | null;
  modelName: string | null;
}

export const DataMethodologyPage: React.FC<DataMethodologyPageProps> = ({
  evaluation,
  modelName,
}) => {
  const ds = evaluation?.dataset_metadata;
  const active = evaluation?.active_model;
  const isLocalResNet =
    active?.active_variant === 'local_resnet_v4' ||
    active?.active_variant === 'local_resnet_v3';

  return (
    <div className="space-y-6 text-xs text-[#AAB6AF]">
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <section className="mv-glass space-y-2.5 rounded-xl p-5">
          <div className="flex items-center gap-2 font-display text-sm font-semibold text-[#DCE4DF]">
            <Database className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
            Dataset Provenance &amp; Coverage
          </div>
          <p>
            Trained on <code className="text-[#C7F36B]">india_climate_train.nc</code>, derived from
            Copernicus ERA5 reanalysis (Hersbach et al. 2020) via Google WeatherBench 2 (Rasp et al.
            2024).
          </p>
          <ul className="list-disc space-y-1 pl-5 text-[#AAB6AF]">
            <li>
              <strong className="text-[#DCE4DF]">Temporal coverage:</strong>{' '}
              {ds
                ? `${ds.date_start} to ${ds.date_end} (${ds.num_days} days, ${ds.daily_gaps} gaps)`
                : '2005-01-01 to 2021-12-31 (6,209 days)'}
            </li>
            <li>
              <strong className="text-[#DCE4DF]">Spatial grid:</strong> 32 × 36 cells of 1°×1°, centres 6.5°–37.5°N (S→N) and
              65.5°–100.5°E (W→E).
            </li>
            <li>
              <strong className="text-[#DCE4DF]">Daily aggregation:</strong> <code>t2m, u10, v10, msl, tcwv</code> are daily
              means of 00/06/12/18 UTC; <code>tp</code> is 24-hour accumulated precipitation.
            </li>
            <li>
              <strong className="text-[#DCE4DF]">Static fields:</strong> <code>land_sea_mask</code> and <code>orography_m</code>{' '}
              bundled offline with local model inference assets.
            </li>
          </ul>
        </section>

        <section className="mv-glass space-y-2.5 rounded-xl p-5">
          <div className="flex items-center gap-2 font-display text-sm font-semibold text-[#DCE4DF]">
            <Cpu className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
            Model Architecture &amp; Training
          </div>
          <p>
            <strong className="text-[#DCE4DF]">
              {active?.model_name ?? modelName ?? 'Active Model Metadata Unavailable'}
            </strong>{' '}
            is a deterministic, CPU-efficient 2D Residual CNN. Forecasts are deterministic point
            trajectories, not probabilistic ensemble distributions.
          </p>
          {active?.checkpoint_sha256 && (
            <p className="font-mono text-[11px] text-[#C7F36B]">
              Active Variant: {active.active_variant} · SHA-256:{' '}
              {active.checkpoint_sha256.slice(0, 20)}...
            </p>
          )}
          {isLocalResNet ? (
            <ul className="list-disc space-y-1 pl-5 text-[#AAB6AF]">
              <li>
                <strong className="text-[#DCE4DF]">24 Input Channels:</strong> 3 historical days × 6 dynamic fields (18) + 2
                static fields (2) + spatial coordinate grids (2) + day-of-year sin/cos (2).
              </li>
              <li>
                <strong className="text-[#DCE4DF]">Architecture:</strong> {active?.architecture_summary}
              </li>
              <li>
                <strong className="text-[#DCE4DF]">Chronological Protocol A Split:</strong> 2005-01-01..2019-12-31 training,
                2020-01-01..2021-12-31 validation (zero leakage, 52 rolling 10-day windows).
              </li>
              <li>
                <strong className="text-[#DCE4DF]">Two-Stage Loss &amp; Physics Regularization:</strong> Mixed MSE + Huber loss,
                heavy-rain weighting, spatial gradient + vorticity/divergence loss, and variance floor.
              </li>
            </ul>
          ) : (
            <ul className="list-disc space-y-1 pl-5 text-[#AAB6AF]">
              <li>
                <strong className="text-[#DCE4DF]">28 Input Channels:</strong> 3 historical days × 6 dynamic fields (18) + 2
                static fields (2) + day-of-year sin/cos (2) + 6 training-only climatology channels (6).
              </li>
              <li>
                <strong className="text-[#DCE4DF]">Residual Output:</strong> Predicts normalised delta added to latest state with
                <code>tp ≥ 0</code> clamped between autoregressive steps.
              </li>
              <li>
                <strong className="text-[#DCE4DF]">Chronological Split:</strong> 2005–2018-08-07 train, 10-day gap,
                2018-08-18–2021-12-31 validation.
              </li>
            </ul>
          )}
        </section>
      </div>

      {/* Six Channels + Derived Wind Display Table */}
      <section className="mv-glass rounded-xl p-5">
        <div className="mb-3 flex items-center gap-2 font-display text-sm font-semibold text-[#DCE4DF]">
          <Layers className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
          Atmospheric Variables: API Contract Units vs Dashboard Presentation Units
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <caption className="visually-hidden">
              Atmospheric climate layers comparing API contract units and dashboard display units
            </caption>
            <thead>
              <tr className="border-b border-[rgba(220,228,223,0.12)] text-[#AAB6AF]">
                <th scope="col" className="py-2 pr-3">Channel</th>
                <th scope="col" className="py-2 px-3">Layer Name</th>
                <th scope="col" className="py-2 px-3">API Contract Unit</th>
                <th scope="col" className="py-2 px-3">Dashboard Display Unit</th>
                <th scope="col" className="py-2 pl-3">Physical Meaning</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[rgba(220,228,223,0.08)]">
              {DISPLAY_LAYERS.map((v) => (
                <tr key={v.key}>
                  <td className="py-2 pr-3 font-mono font-semibold text-[#C7F36B]">
                    {v.channelIndex !== null ? `${v.channelIndex}: ${v.key}` : `derived: ${v.key}`}
                  </td>
                  <td className="py-2 px-3 text-[#DCE4DF]">{v.label}</td>
                  <td className="py-2 px-3 font-mono text-[#AAB6AF]">{v.apiUnit}</td>
                  <td className="py-2 px-3 font-mono text-amber-300">{v.unit}</td>
                  <td className="py-2 pl-3 text-[#AAB6AF]">{v.description}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Perturbation Math & Limitations */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <section className="mv-glass space-y-2 rounded-xl p-5">
          <div className="flex items-center gap-2 font-display text-sm font-semibold text-[#DCE4DF]">
            <BookOpen className="h-4 w-4 text-[#C7F36B]" aria-hidden="true" />
            Perturbation Mathematics &amp; Baselines
          </div>
          <p className="text-[#AAB6AF]">
            Perturbations Δx in physical contract units are added exclusively to the most recent input
            state <code className="text-[#DCE4DF]">init_states[-1]</code> before normalisation. Official scenarios:
          </p>
          <ul className="list-disc space-y-1 pl-5 text-[#AAB6AF]">
            <li>
              <strong className="text-[#DCE4DF]">Warm Bay of Bengal:</strong> +3.0 K (+3.0 °C Δ){' '}
              <code className="text-[#DCE4DF]">t2m</code>, +15% current{' '}
              <code className="text-[#DCE4DF]">tcwv</code> over 8°–20°N, 82°–94°E.
            </li>
            <li>
              <strong className="text-[#DCE4DF]">Arabian Sea Monsoon Stall:</strong> −40%{' '}
              <code className="text-[#DCE4DF]">u10</code> and{' '}
              <code className="text-[#DCE4DF]">v10</code> over 8°–20°N, 65°–75°E.
            </li>
            <li>
              <strong className="text-[#DCE4DF]">Baselines:</strong> Persistence (repeat{' '}
              <code className="text-[#DCE4DF]">init_states[-1]</code>) and 15-day smoothed 366-day
              training climatology.
            </li>
          </ul>
        </section>

        <section className="space-y-2 rounded-xl border border-amber-500/30 bg-amber-950/15 p-5">
          <div className="flex items-center gap-2 font-display text-sm font-semibold text-amber-200">
            <ShieldAlert className="h-4 w-4 text-amber-300" aria-hidden="true" />
            Scientific Limitations &amp; Attribution
          </div>
          <ul className="list-disc space-y-1 pl-5 text-amber-100/85">
            <li>1°×1° (~111 km) spatial resolution smooths mesoscale convective extremes.</li>
            <li>
              Single deterministic trajectory per run; Day-8 synoptic timing errors cap anomaly skill
              relative to multi-member NWP ensembles.
            </li>
            <li>
              <code>monsoon_stall</code> passes peak JJAS propagation checks but relaxes rapidly during
              convectively stable DJF/MAM months.
            </li>
            <li>
              Code licensed under MIT; ERA5 reanalysis &amp; DataMeet India boundaries licensed under CC
              BY 4.0 (Copernicus / WeatherBench 2 &amp; DataMeet attribution in <code>NOTICE</code>).
            </li>
          </ul>
        </section>
      </div>
    </div>
  );
};
