import { useState } from "react";
import type { InvestigationQueueItem } from "@/types/api";
import { RiskBadge } from "./RiskBadge";
import { resolveInvestigation } from "@/services/api";

interface Props {
  item: InvestigationQueueItem;
  onClose: () => void;
  onResolved: () => void;
}

const ACTION_CLS =
  "border border-gray-200 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-400 w-full";

export function InvestigationModal({ item, onClose, onResolved }: Props) {
  const [analystId, setAnalystId] = useState("");
  const [resolution, setResolution] = useState<"APPROVE" | "BLOCK">("APPROVE");
  const [notes, setNotes] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleResolve() {
    if (!analystId.trim()) {
      setError("Analyst ID is required");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      await resolveInvestigation(item.transaction_id, {
        analyst_id: analystId,
        resolution,
        notes,
      });
      onResolved();
      onClose();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to resolve");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div
      className="fixed inset-0 bg-black/40 flex items-center justify-center z-50 p-4"
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <div className="bg-white rounded-2xl shadow-2xl max-w-lg w-full p-6 flex flex-col gap-4">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-bold text-gray-800">Investigation Review</h2>
          <button
            onClick={onClose}
            className="text-gray-400 hover:text-gray-600 text-2xl leading-none"
          >
            ×
          </button>
        </div>

        <div className="bg-gray-50 rounded-xl p-4 flex flex-col gap-2 text-sm">
          <div className="flex justify-between">
            <span className="text-gray-500">Amount</span>
            <span className="font-semibold">
              ${item.amount.toLocaleString("en-US", { minimumFractionDigits: 2 })}
            </span>
          </div>
          <div className="flex justify-between items-center">
            <span className="text-gray-500">Risk Level</span>
            <RiskBadge level={item.risk_level} />
          </div>
          <div className="flex justify-between">
            <span className="text-gray-500">ML Score</span>
            <span className="font-mono">{(item.ml_score * 100).toFixed(1)}%</span>
          </div>
          <div>
            <span className="text-gray-500">Summary</span>
            <p className="mt-1 text-gray-700">{item.investigation_summary}</p>
          </div>
        </div>

        <div className="flex flex-col gap-3">
          <div>
            <label className="text-xs font-medium text-gray-600">Analyst ID *</label>
            <input
              className={`${ACTION_CLS} mt-1`}
              placeholder="analyst-uuid"
              value={analystId}
              onChange={(e) => setAnalystId(e.target.value)}
            />
          </div>
          <div>
            <label className="text-xs font-medium text-gray-600">Resolution</label>
            <select
              className={`${ACTION_CLS} mt-1`}
              value={resolution}
              onChange={(e) => setResolution(e.target.value as "APPROVE" | "BLOCK")}
            >
              <option value="APPROVE">Approve (false positive)</option>
              <option value="BLOCK">Block (confirmed fraud)</option>
            </select>
          </div>
          <div>
            <label className="text-xs font-medium text-gray-600">Notes (optional)</label>
            <textarea
              className={`${ACTION_CLS} mt-1 resize-none`}
              rows={2}
              placeholder="Investigation notes…"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
            />
          </div>
        </div>

        {error && <p className="text-red-500 text-xs">{error}</p>}

        <div className="flex gap-3">
          <button
            onClick={onClose}
            className="flex-1 border border-gray-200 rounded-lg py-2 text-sm text-gray-600 hover:bg-gray-50 transition-colors"
          >
            Cancel
          </button>
          <button
            onClick={handleResolve}
            disabled={loading}
            className="flex-1 bg-blue-600 text-white rounded-lg py-2 text-sm font-medium hover:bg-blue-700 disabled:opacity-50 transition-colors"
          >
            {loading ? "Saving…" : "Submit Resolution"}
          </button>
        </div>
      </div>
    </div>
  );
}
