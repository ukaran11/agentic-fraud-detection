import { useState } from "react";
import { AnalyticsPanel } from "@/components/AnalyticsPanel";
import { InvestigationQueue } from "@/components/InvestigationQueue";
import { InvestigationModal } from "@/components/InvestigationModal";
import { TransactionForm } from "@/components/TransactionForm";
import { SystemStatus } from "@/components/SystemStatus";
import { useAnalytics, useHealth, useInvestigationQueue } from "@/hooks/useDashboard";
import type { InvestigationQueueItem } from "@/types/api";

type Tab = "analyze" | "queue" | "analytics";

export function Dashboard() {
  const [tab, setTab] = useState<Tab>("analyze");
  const [selectedItem, setSelectedItem] = useState<InvestigationQueueItem | null>(null);

  const { data: analytics, loading: analyticsLoading, refresh: refreshAnalytics } =
    useAnalytics();
  const { queue, loading: queueLoading, refresh: refreshQueue } =
    useInvestigationQueue();
  const health = useHealth();

  const tabs: { key: Tab; label: string; badge?: number }[] = [
    { key: "analyze", label: "Analyse Transaction" },
    { key: "queue", label: "Investigation Queue", badge: queue.length || undefined },
    { key: "analytics", label: "Analytics" },
  ];

  return (
    <div className="min-h-screen bg-gray-50 text-gray-900">
      {/* Header */}
      <header className="bg-white border-b border-gray-100 px-6 py-4 flex items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-blue-600 flex items-center justify-center text-white font-bold text-sm">
            F
          </div>
          <h1 className="text-lg font-bold tracking-tight">
            Fraud Detection <span className="text-blue-600">AI</span>
          </h1>
        </div>
        <SystemStatus health={health} />
      </header>

      {/* Tabs */}
      <div className="bg-white border-b border-gray-100 px-6">
        <nav className="flex gap-0">
          {tabs.map(({ key, label, badge }) => (
            <button
              key={key}
              onClick={() => setTab(key)}
              className={`px-4 py-3 text-sm font-medium border-b-2 transition-colors ${
                tab === key
                  ? "border-blue-600 text-blue-600"
                  : "border-transparent text-gray-500 hover:text-gray-800"
              }`}
            >
              {label}
              {badge !== undefined && (
                <span className="ml-2 bg-red-500 text-white text-xs rounded-full px-1.5 py-0.5">
                  {badge}
                </span>
              )}
            </button>
          ))}
        </nav>
      </div>

      {/* Content */}
      <main className="max-w-5xl mx-auto px-4 py-8">
        {tab === "analyze" && (
          <div className="bg-white rounded-2xl shadow p-6">
            <h2 className="text-base font-semibold text-gray-700 mb-5">
              Submit a transaction for AI-powered fraud analysis
            </h2>
            <TransactionForm />
          </div>
        )}

        {tab === "queue" && (
          <div className="bg-white rounded-2xl shadow p-6">
            <div className="flex items-center justify-between mb-5">
              <h2 className="text-base font-semibold text-gray-700">
                Pending Investigations
              </h2>
              <button
                onClick={refreshQueue}
                className="text-xs text-blue-600 hover:text-blue-700 font-medium"
              >
                Refresh
              </button>
            </div>
            <InvestigationQueue
              queue={queue}
              loading={queueLoading}
              onSelect={setSelectedItem}
            />
          </div>
        )}

        {tab === "analytics" && (
          <div className="flex flex-col gap-4">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold text-gray-700">Today's Overview</h2>
              <button
                onClick={refreshAnalytics}
                className="text-xs text-blue-600 hover:text-blue-700 font-medium"
              >
                Refresh
              </button>
            </div>
            <AnalyticsPanel data={analytics} loading={analyticsLoading} />
          </div>
        )}
      </main>

      {/* Investigation modal */}
      {selectedItem && (
        <InvestigationModal
          item={selectedItem}
          onClose={() => setSelectedItem(null)}
          onResolved={() => {
            setSelectedItem(null);
            refreshQueue();
            refreshAnalytics();
          }}
        />
      )}
    </div>
  );
}
