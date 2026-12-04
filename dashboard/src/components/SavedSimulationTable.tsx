import React, { useState } from 'react';
import {
  Check,
  Database,
  Download,
  Edit3,
  Eye,
  GitCompare,
  Search,
  Trash2,
  X,
} from 'lucide-react';
import { DbStatus, SavedSimulationRun } from '../types/climate';
import { SCENARIOS } from '../services/api';
import { exportSavedRunJson } from '../services/exporters';
import { EmptyState } from './EmptyState';

interface SavedSimulationTableProps {
  dbStatus: DbStatus | null;
  runs: SavedSimulationRun[];
  total: number;
  page: number;
  pageSize: number;
  search: string;
  scenarioFilter: string;
  onSearchChange: (v: string) => void;
  onScenarioFilterChange: (v: string) => void;
  onPageChange: (nextPage: number) => void;
  onRename: (id: number, newName: string) => Promise<void>;
  onDelete: (id: number) => Promise<void>;
  onOpenRun: (run: SavedSimulationRun) => void;
  compareIds: number[];
  onToggleCompare: (id: number) => void;
}

export const SavedSimulationTable: React.FC<SavedSimulationTableProps> = ({
  dbStatus,
  runs,
  total,
  page,
  pageSize,
  search,
  scenarioFilter,
  onSearchChange,
  onScenarioFilterChange,
  onPageChange,
  onRename,
  onDelete,
  onOpenRun,
  compareIds,
  onToggleCompare,
}) => {
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editName, setEditName] = useState<string>('');
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <div className="mv-glass space-y-4 rounded-xl p-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Database className="h-4 w-4 text-[#C7F36B]" />
          <h3 className="font-display text-sm font-semibold text-[#DCE4DF]">
            Saved Simulation Runs ({total})
          </h3>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[#9EB0A6]" />
            <input
              type="search"
              value={search}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="Search name or window..."
              aria-label="Search saved simulations"
              className="rounded-lg border border-white/15 bg-[#0D1210] pl-8 pr-3 py-1.5 text-xs text-[#DCE4DF] placeholder:text-[#9EB0A6]"
            />
          </div>

          <select
            value={scenarioFilter}
            onChange={(e) => onScenarioFilterChange(e.target.value)}
            aria-label="Filter saved simulations by scenario"
            className="rounded-lg border border-white/15 bg-[#0D1210] px-2.5 py-1.5 text-xs text-[#DCE4DF]"
          >
            <option value="all">All Scenarios</option>
            {SCENARIOS.map((s) => (
              <option key={s.key} value={s.key}>
                {s.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      {!dbStatus?.connected ? (
        <EmptyState
          title="Neon PostgreSQL Offline"
          description="Inference continues offline without database access. Connect DATABASE_URL on the backend to persist and manage simulation history."
        />
      ) : runs.length === 0 ? (
        <EmptyState
          title="No Saved Simulation Runs Found"
          description="Adjust your search filter or save a simulation from Forecast Studio or Scenario Lab."
        />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <caption className="visually-hidden">Saved simulation runs persisted in Neon PostgreSQL</caption>
            <thead>
              <tr className="border-b border-[rgba(220,228,223,0.14)] text-[11px] text-[#AAB6AF]">
                <th scope="col" className="py-2 pr-2">Cmp</th>
                <th scope="col" className="py-2 px-2">ID</th>
                <th scope="col" className="py-2 px-2">Name</th>
                <th scope="col" className="py-2 px-2">Scenario</th>
                <th scope="col" className="py-2 px-2">Window</th>
                <th scope="col" className="py-2 px-2 text-right">Inf (ms)</th>
                <th scope="col" className="py-2 px-2 text-right">Peak |Δ Rain|</th>
                <th scope="col" className="py-2 px-2">Created</th>
                <th scope="col" className="py-2 pl-2 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[rgba(220,228,223,0.08)]">
              {runs.map((run) => {
                const maxDeltaTp = run.regional_summary.reduce(
                  (acc, r) => Math.max(acc, Math.abs(r.deltaTp || 0)),
                  0,
                );
                const isEditing = editingId === run.id;
                const isConfirming = confirmDeleteId === run.id;
                const isCompared = compareIds.includes(run.id);

                return (
                  <tr key={run.id} className="hover:bg-[rgba(220,228,223,0.04)]">
                    <td className="py-2.5 pr-2">
                      <button
                        type="button"
                        onClick={() => onToggleCompare(run.id)}
                        aria-label={`Select run #${run.id} for comparison`}
                        className={`rounded p-1 border ${
                          isCompared
                            ? 'border-[#C7F36B] bg-[#C7F36B]/20 text-[#C7F36B]'
                            : 'border-white/15 text-[#9EB0A6] hover:text-[#DCE4DF]'
                        }`}
                      >
                        <GitCompare className="h-3 w-3" />
                      </button>
                    </td>
                    <td className="py-2.5 px-2 font-mono text-[#9EB0A6]">#{run.id}</td>
                    <td className="py-2.5 px-2 font-medium text-[#DCE4DF]">
                      {isEditing ? (
                        <div className="flex items-center gap-1">
                          <input
                            type="text"
                            value={editName}
                            onChange={(e) => setEditName(e.target.value)}
                            className="w-36 rounded border border-[#C7F36B]/50 bg-[#0D1210] px-2 py-0.5 text-xs text-[#DCE4DF]"
                          />
                          <button
                            type="button"
                            onClick={async () => {
                              if (editName.trim()) {
                                await onRename(run.id, editName.trim());
                                setEditingId(null);
                              }
                            }}
                            aria-label="Save name"
                            className="rounded p-1 text-[#C7F36B] hover:bg-[#C7F36B]/15"
                          >
                            <Check className="h-3.5 w-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => setEditingId(null)}
                            aria-label="Cancel rename"
                            className="rounded p-1 text-[#AAB6AF] hover:bg-white/10"
                          >
                            <X className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      ) : (
                        <span>{run.name}</span>
                      )}
                    </td>
                    <td className="py-2.5 px-2 text-[#C7F36B]">{run.scenario}</td>
                    <td className="py-2.5 px-2 text-[#AAB6AF]">{run.window_label}</td>
                    <td className="py-2.5 px-2 text-right font-mono text-[#AAB6AF]">
                      {run.inference_ms.toFixed(1)}
                    </td>
                    <td className="py-2.5 px-2 text-right font-mono text-amber-300">
                      {maxDeltaTp.toFixed(3)} mm/d
                    </td>
                    <td className="py-2.5 px-2 text-[11px] text-[#9EB0A6]">
                      {new Date(run.created_at).toLocaleString()}
                    </td>
                    <td className="py-2.5 pl-2 text-right">
                      {isConfirming ? (
                        <span className="inline-flex items-center gap-1">
                          <button
                            type="button"
                            onClick={async () => {
                              await onDelete(run.id);
                              setConfirmDeleteId(null);
                            }}
                            className="rounded bg-rose-600 px-2 py-0.5 text-[10px] font-semibold text-[#DCE4DF] hover:bg-rose-500"
                          >
                            Confirm
                          </button>
                          <button
                            type="button"
                            onClick={() => setConfirmDeleteId(null)}
                            className="rounded border border-white/15 px-1.5 py-0.5 text-[10px] text-[#AAB6AF]"
                          >
                            Cancel
                          </button>
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1">
                          <button
                            type="button"
                            onClick={() => onOpenRun(run)}
                            title="Inspect saved run"
                            aria-label={`Inspect run #${run.id}`}
                            className="rounded p-1 text-[#AAB6AF] hover:bg-white/10 hover:text-[#C7F36B]"
                          >
                            <Eye className="h-3.5 w-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              setEditingId(run.id);
                              setEditName(run.name);
                            }}
                            title="Rename run"
                            aria-label={`Rename run #${run.id}`}
                            className="rounded p-1 text-[#AAB6AF] hover:bg-white/10 hover:text-amber-300"
                          >
                            <Edit3 className="h-3.5 w-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => exportSavedRunJson(run)}
                            title="Export JSON"
                            aria-label={`Export run #${run.id} JSON`}
                            className="rounded p-1 text-[#AAB6AF] hover:bg-white/10 hover:text-[#D9FF89]"
                          >
                            <Download className="h-3.5 w-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => setConfirmDeleteId(run.id)}
                            title="Delete run"
                            aria-label={`Delete run #${run.id}`}
                            className="rounded p-1 text-[#AAB6AF] hover:bg-rose-500/15 hover:text-rose-300"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {dbStatus?.connected && totalPages > 1 && (
        <div className="flex items-center justify-between border-t border-white/10 pt-3 text-xs text-[#AAB6AF]">
          <span>
            Page {page + 1} of {totalPages}
          </span>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={page <= 0}
              onClick={() => onPageChange(page - 1)}
              className="rounded border border-white/15 px-2.5 py-1 hover:bg-white/10 disabled:opacity-40"
            >
              Previous
            </button>
            <button
              type="button"
              disabled={page + 1 >= totalPages}
              onClick={() => onPageChange(page + 1)}
              className="rounded border border-white/15 px-2.5 py-1 hover:bg-white/10 disabled:opacity-40"
            >
              Next
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
