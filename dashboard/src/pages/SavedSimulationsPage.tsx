import React, { useState } from 'react';
import { GitCompare, Save, X } from 'lucide-react';
import { DbStatus, SavedSimulationRun } from '../types/climate';
import { SavedSimulationTable } from '../components/SavedSimulationTable';

interface SavedSimulationsPageProps {
  dbStatus: DbStatus | null;
  runs: SavedSimulationRun[];
  total: number;
  page: number;
  pageSize: number;
  search: string;
  scenarioFilter: string;
  canSaveCurrent: boolean;
  onSearchChange: (v: string) => void;
  onScenarioFilterChange: (v: string) => void;
  onPageChange: (next: number) => void;
  onSaveCurrent: (customName: string, notes: string) => Promise<void>;
  onRename: (id: number, name: string) => Promise<void>;
  onDelete: (id: number) => Promise<void>;
}

export const SavedSimulationsPage: React.FC<SavedSimulationsPageProps> = ({
  dbStatus,
  runs,
  total,
  page,
  pageSize,
  search,
  scenarioFilter,
  canSaveCurrent,
  onSearchChange,
  onScenarioFilterChange,
  onPageChange,
  onSaveCurrent,
  onRename,
  onDelete,
}) => {
  const [saveName, setSaveName] = useState('');
  const [saveNotes, setSaveNotes] = useState('');
  const [saving, setSaving] = useState(false);
  const [inspectedRun, setInspectedRun] = useState<SavedSimulationRun | null>(null);
  const [compareIds, setCompareIds] = useState<number[]>([]);

  const toggleCompare = (id: number) => {
    setCompareIds((prev) => {
      if (prev.includes(id)) return prev.filter((x) => x !== id);
      if (prev.length >= 2) return [prev[1], id];
      return [...prev, id];
    });
  };

  const comparedRuns = compareIds
    .map((id) => runs.find((r) => r.id === id))
    .filter((r): r is SavedSimulationRun => Boolean(r));

  return (
    <div className="space-y-6">
      {/* Save Current Simulation Bar */}
      <div className="mv-glass rounded-xl p-4">
        <div className="mb-2 flex items-center justify-between">
          <h2 className="font-display text-sm font-semibold text-[#DCE4DF]">
            Save Current Simulation Summary to Neon PostgreSQL
          </h2>
          <span className="text-[11px] text-[#AAB6AF]">
            Stores lightweight metadata &amp; regional indicators (~3 KB/row)
          </span>
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <input
            type="text"
            value={saveName}
            onChange={(e) => setSaveName(e.target.value)}
            placeholder="Custom simulation name (e.g., Jul BoB +3K test)"
            className="rounded-lg border border-white/15 bg-[#0D1210] px-3 py-2 text-xs text-[#DCE4DF] placeholder:text-[#9EB0A6]"
          />
          <input
            type="text"
            value={saveNotes}
            onChange={(e) => setSaveNotes(e.target.value)}
            placeholder="Optional analyst notes..."
            className="rounded-lg border border-white/15 bg-[#0D1210] px-3 py-2 text-xs text-[#DCE4DF] placeholder:text-[#9EB0A6]"
          />
          <button
            type="button"
            disabled={!canSaveCurrent || !dbStatus?.connected || saving}
            onClick={async () => {
              setSaving(true);
              try {
                await onSaveCurrent(saveName, saveNotes);
                setSaveName('');
                setSaveNotes('');
              } finally {
                setSaving(false);
              }
            }}
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-[#C7F36B] px-4 py-2 text-xs font-semibold text-[#080B0A] shadow-lime-soft hover:bg-[#D9FF89] disabled:opacity-40"
          >
            <Save className="h-3.5 w-3.5" />
            {saving ? 'Saving...' : 'Save Current Run'}
          </button>
        </div>
      </div>

      {/* Side-by-side comparison if 2 runs selected */}
      {comparedRuns.length === 2 && (
        <div className="mv-glass-active rounded-xl p-4">
          <div className="mb-3 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <GitCompare className="h-4 w-4 text-[#C7F36B]" />
              <h3 className="font-display text-sm font-semibold text-[#DCE4DF]">
                Comparing #{comparedRuns[0].id} ({comparedRuns[0].name}) vs #{comparedRuns[1].id} (
                {comparedRuns[1].name})
              </h3>
            </div>
            <button
              type="button"
              onClick={() => setCompareIds([])}
              className="rounded-lg border border-[rgba(220,228,223,0.16)] bg-[#111815] px-2.5 py-0.5 text-[11px] text-[#DCE4DF] hover:border-[#C7F36B]/45 hover:bg-[rgba(220,228,223,0.08)]"
            >
              Clear Compare
            </button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <caption className="visually-hidden">Side-by-side regional summary comparison</caption>
              <thead>
                <tr className="border-b border-[rgba(220,228,223,0.14)] text-[#AAB6AF]">
                  <th scope="col" className="py-2 pr-3">Region</th>
                  <th scope="col" className="py-2 px-3 text-right">#{comparedRuns[0].id} Δ Rain (mm/d)</th>
                  <th scope="col" className="py-2 px-3 text-right">#{comparedRuns[1].id} Δ Rain (mm/d)</th>
                  <th scope="col" className="py-2 px-3 text-right">#{comparedRuns[0].id} Δ T2m (°C)</th>
                  <th scope="col" className="py-2 pl-3 text-right">#{comparedRuns[1].id} Δ T2m (°C)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[rgba(220,228,223,0.08)]">
                {comparedRuns[0].regional_summary.map((r0, idx) => {
                  const r1 = comparedRuns[1].regional_summary[idx];
                  return (
                    <tr key={r0.region}>
                      <td className="py-2 pr-3 font-medium text-[#DCE4DF]">{r0.region}</td>
                      <td className="py-2 px-3 text-right font-mono text-[#C7F36B]">
                        {(r0.deltaTp ?? 0).toFixed(3)}
                      </td>
                      <td className="py-2 px-3 text-right font-mono text-amber-300">
                        {(r1?.deltaTp ?? 0).toFixed(3)}
                      </td>
                      <td className="py-2 px-3 text-right font-mono text-[#AAB6AF]">
                        {(r0.deltaT2m ?? 0).toFixed(3)}
                      </td>
                      <td className="py-2 pl-3 text-right font-mono text-[#AAB6AF]">
                        {(r1?.deltaT2m ?? 0).toFixed(3)}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <SavedSimulationTable
        dbStatus={dbStatus}
        runs={runs}
        total={total}
        page={page}
        pageSize={pageSize}
        search={search}
        scenarioFilter={scenarioFilter}
        onSearchChange={onSearchChange}
        onScenarioFilterChange={onScenarioFilterChange}
        onPageChange={onPageChange}
        onRename={onRename}
        onDelete={onDelete}
        onOpenRun={(run) => setInspectedRun(run)}
        compareIds={compareIds}
        onToggleCompare={toggleCompare}
      />

      {/* Run Detail Modal */}
      {inspectedRun && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-[#080B0A]/80 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
        >
          <div className="mv-panel max-h-[85vh] w-full max-w-2xl overflow-y-auto rounded-xl p-5 shadow-2xl">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h3 className="font-display text-sm font-semibold text-[#DCE4DF]">
                  #{inspectedRun.id} — {inspectedRun.name}
                </h3>
                <p className="text-[11px] text-[#AAB6AF]">
                  {inspectedRun.scenario} · {inspectedRun.window_label} · {inspectedRun.model_version} ·{' '}
                  {inspectedRun.inference_ms.toFixed(1)} ms
                </p>
              </div>
              <button
                type="button"
                onClick={() => setInspectedRun(null)}
                aria-label="Close run details"
                className="rounded p-1 text-[#AAB6AF] hover:bg-white/10 hover:text-[#DCE4DF]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            {inspectedRun.notes && (
              <p className="mb-3 rounded-lg border border-[rgba(220,228,223,0.12)] bg-[#0D1210] px-3 py-2 text-xs text-[#DCE4DF]">
                Notes: {inspectedRun.notes}
              </p>
            )}
            <table className="w-full text-left text-xs">
              <caption className="visually-hidden">Saved run regional summary details</caption>
              <thead>
                <tr className="border-b border-[rgba(220,228,223,0.14)] text-[#AAB6AF]">
                  <th scope="col" className="py-2 pr-2">Region</th>
                  <th scope="col" className="py-2 px-2 text-right">Prime Rain</th>
                  <th scope="col" className="py-2 px-2 text-right">Multiverse Rain</th>
                  <th scope="col" className="py-2 px-2 text-right">Δ Rain (mm/d)</th>
                  <th scope="col" className="py-2 pl-2 text-right">Δ T2m (°C)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[rgba(220,228,223,0.08)]">
                {inspectedRun.regional_summary.map((r) => (
                  <tr key={r.region}>
                    <td className="py-2 pr-2 text-[#DCE4DF]">{r.region}</td>
                    <td className="py-2 px-2 text-right font-mono text-[#C7F36B]">
                      {(r.normalMeanTp ?? 0).toFixed(2)}
                    </td>
                    <td className="py-2 px-2 text-right font-mono text-amber-300">
                      {(r.perturbedMeanTp ?? 0).toFixed(2)}
                    </td>
                    <td className="py-2 px-2 text-right font-mono text-[#DCE4DF]">
                      {(r.deltaTp ?? 0).toFixed(3)}
                    </td>
                    <td className="py-2 pl-2 text-right font-mono text-[#AAB6AF]">
                      {(r.deltaT2m ?? 0).toFixed(3)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
