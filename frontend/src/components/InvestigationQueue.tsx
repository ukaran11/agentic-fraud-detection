import type { InvestigationQueueItem } from "@/types/api";
import { RiskBadge } from "./RiskBadge";

interface Props {
  queue: InvestigationQueueItem[];
  loading: boolean;
  onSelect: (item: InvestigationQueueItem) => void;
}

export function InvestigationQueue({ queue, loading, onSelect }: Props) {
  if (loading) {
    return (
      <div className="flex flex-col gap-2">
        {Array.from({ length: 5 }).map((_, i) => (
          <div key={i} className="bg-gray-100 rounded-xl h-14 animate-pulse" />
        ))}
      </div>
    );
  }

  if (queue.length === 0) {
    return (
      <div className="flex items-center justify-center h-32 text-gray-400 text-sm">
        No pending investigations
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-2 overflow-y-auto max-h-[480px] pr-1">
      {queue.map((item) => (
        <button
          key={item.transaction_id}
          onClick={() => onSelect(item)}
          className="bg-white rounded-xl shadow p-4 text-left hover:bg-gray-50 transition-colors"
        >
          <div className="flex items-center justify-between gap-2">
            <div className="min-w-0">
              <p className="text-xs text-gray-500 truncate">
                User: {item.user_id.slice(0, 8)}…
              </p>
              <p className="font-semibold text-gray-800">
                ${item.amount.toLocaleString("en-US", { minimumFractionDigits: 2 })}
              </p>
              <p className="text-xs text-gray-400 truncate">{item.investigation_summary}</p>
            </div>
            <div className="flex flex-col items-end gap-1 flex-shrink-0">
              <RiskBadge level={item.risk_level} />
              <span className="text-xs text-gray-400">
                score: {(item.ml_score * 100).toFixed(0)}%
              </span>
            </div>
          </div>
        </button>
      ))}
    </div>
  );
}
