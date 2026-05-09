import type { AnalyticsSummary } from "@/types/api";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

interface Props {
  data: AnalyticsSummary | null;
  loading: boolean;
}

function Stat({
  label,
  value,
  colour,
}: {
  label: string;
  value: string | number;
  colour: string;
}) {
  return (
    <div className="bg-white rounded-2xl shadow p-5 flex flex-col gap-1">
      <p className="text-sm text-gray-500">{label}</p>
      <p className={`text-3xl font-bold ${colour}`}>{value}</p>
    </div>
  );
}

export function AnalyticsPanel({ data, loading }: Props) {
  if (loading) {
    return (
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {Array.from({ length: 4 }).map((_, i) => (
          <div key={i} className="bg-gray-100 rounded-2xl h-24 animate-pulse" />
        ))}
      </div>
    );
  }

  if (!data) {
    return (
      <p className="text-red-500 text-sm">Analytics unavailable — is the backend running?</p>
    );
  }

  const topMerchants = data.top_risk_merchants.slice(0, 5).map((m, i) => ({
    name: m.merchant_id.slice(0, 8),
    rate: parseFloat((m.fraud_rate * 100).toFixed(1)),
  }));

  return (
    <div className="flex flex-col gap-6">
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat
          label="Transactions Today"
          value={data.total_transactions_today.toLocaleString()}
          colour="text-gray-800"
        />
        <Stat
          label="Flagged"
          value={data.flagged_count.toLocaleString()}
          colour="text-yellow-600"
        />
        <Stat
          label="Blocked"
          value={data.blocked_count.toLocaleString()}
          colour="text-red-600"
        />
        <Stat
          label="Fraud Rate"
          value={`${data.fraud_rate_percent.toFixed(2)}%`}
          colour="text-red-700"
        />
      </div>

      {topMerchants.length > 0 && (
        <div className="bg-white rounded-2xl shadow p-5">
          <h3 className="text-sm font-semibold text-gray-600 mb-4">
            Top Risk Merchants (fraud rate %)
          </h3>
          <ResponsiveContainer width="100%" height={180}>
            <LineChart data={topMerchants}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="name" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Line type="monotone" dataKey="rate" stroke="#ef4444" strokeWidth={2} dot />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}
