import { useState } from "react";
import type { AnalysisResult, TransactionInput } from "@/types/api";
import { analyzeTransaction } from "@/services/api";
import { RiskBadge } from "./RiskBadge";

const CATEGORIES = ["grocery", "gas", "restaurant", "electronics", "travel"] as const;

function Field({
  label,
  children,
}: {
  label: string;
  children: React.ReactNode;
}) {
  return (
    <div className="flex flex-col gap-1">
      <label className="text-xs font-medium text-gray-600">{label}</label>
      {children}
    </div>
  );
}

const INPUT_CLS =
  "border border-gray-200 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-400";

export function TransactionForm() {
  const [form, setForm] = useState<Partial<TransactionInput>>({
    merchant_category: "grocery",
    card_present: true,
    is_international: false,
  });
  const [result, setResult] = useState<AnalysisResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function set<K extends keyof TransactionInput>(k: K, v: TransactionInput[K]) {
    setForm((prev) => ({ ...prev, [k]: v }));
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!form.user_id || !form.merchant_id || !form.amount) {
      setError("User ID, Merchant ID, and Amount are required.");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const payload: TransactionInput = {
        user_id: form.user_id!,
        merchant_id: form.merchant_id!,
        amount: Number(form.amount),
        merchant_category: form.merchant_category as TransactionInput["merchant_category"],
        transaction_timestamp: new Date().toISOString(),
        card_present: !!form.card_present,
        is_international: !!form.is_international,
        ...(form.user_avg_transaction !== undefined && {
          user_avg_transaction: Number(form.user_avg_transaction),
        }),
        ...(form.merchant_fraud_rate !== undefined && {
          merchant_fraud_rate: Number(form.merchant_fraud_rate),
        }),
      };
      const res = await analyzeTransaction(payload);
      setResult(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Request failed");
    } finally {
      setLoading(false);
    }
  }

  const actionColour =
    result?.action_taken === "BLOCK"
      ? "text-red-600"
      : result?.action_taken === "REVIEW"
      ? "text-yellow-600"
      : "text-green-600";

  return (
    <div className="flex flex-col gap-6">
      <form onSubmit={handleSubmit} className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Field label="User ID *">
          <input
            className={INPUT_CLS}
            placeholder="user-uuid"
            value={form.user_id ?? ""}
            onChange={(e) => set("user_id", e.target.value)}
          />
        </Field>
        <Field label="Merchant ID *">
          <input
            className={INPUT_CLS}
            placeholder="merchant-uuid"
            value={form.merchant_id ?? ""}
            onChange={(e) => set("merchant_id", e.target.value)}
          />
        </Field>
        <Field label="Amount (USD) *">
          <input
            type="number"
            min="0.01"
            step="0.01"
            className={INPUT_CLS}
            placeholder="150.00"
            value={form.amount ?? ""}
            onChange={(e) => set("amount", parseFloat(e.target.value))}
          />
        </Field>
        <Field label="Category">
          <select
            className={INPUT_CLS}
            value={form.merchant_category}
            onChange={(e) =>
              set("merchant_category", e.target.value as TransactionInput["merchant_category"])
            }
          >
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>
                {c.charAt(0).toUpperCase() + c.slice(1)}
              </option>
            ))}
          </select>
        </Field>
        <Field label="User Avg Transaction">
          <input
            type="number"
            min="0"
            step="0.01"
            className={INPUT_CLS}
            placeholder="optional"
            value={form.user_avg_transaction ?? ""}
            onChange={(e) => set("user_avg_transaction", parseFloat(e.target.value))}
          />
        </Field>
        <Field label="Merchant Fraud Rate (0-1)">
          <input
            type="number"
            min="0"
            max="1"
            step="0.001"
            className={INPUT_CLS}
            placeholder="optional"
            value={form.merchant_fraud_rate ?? ""}
            onChange={(e) => set("merchant_fraud_rate", parseFloat(e.target.value))}
          />
        </Field>
        <Field label="Card Present">
          <select
            className={INPUT_CLS}
            value={form.card_present ? "yes" : "no"}
            onChange={(e) => set("card_present", e.target.value === "yes")}
          >
            <option value="yes">Yes</option>
            <option value="no">No</option>
          </select>
        </Field>
        <Field label="International">
          <select
            className={INPUT_CLS}
            value={form.is_international ? "yes" : "no"}
            onChange={(e) => set("is_international", e.target.value === "yes")}
          >
            <option value="no">No</option>
            <option value="yes">Yes</option>
          </select>
        </Field>
        <div className="sm:col-span-2">
          {error && <p className="text-red-500 text-xs mb-2">{error}</p>}
          <button
            type="submit"
            disabled={loading}
            className="w-full bg-blue-600 text-white rounded-lg py-2.5 font-medium hover:bg-blue-700 disabled:opacity-50 transition-colors"
          >
            {loading ? "Analysing…" : "Analyse Transaction"}
          </button>
        </div>
      </form>

      {result && (
        <div className="bg-gray-50 rounded-2xl p-5 flex flex-col gap-3">
          <div className="flex items-center justify-between">
            <span className="text-sm text-gray-500 font-mono truncate">
              {result.transaction_id}
            </span>
            <span className={`text-lg font-bold ${actionColour}`}>
              {result.action_taken}
            </span>
          </div>
          <div className="flex gap-3 items-center flex-wrap">
            <span className="text-sm text-gray-600">
              ML Score:{" "}
              <strong>{(result.ml_score * 100).toFixed(1)}%</strong>
            </span>
            {result.verdict && <RiskBadge level={result.verdict.risk_level} />}
            <span className="text-xs text-gray-400">
              {result.processing_time_ms}ms
            </span>
          </div>
          {result.verdict && (
            <div className="text-sm text-gray-700 bg-white rounded-xl p-3 border border-gray-100">
              <p className="font-medium mb-1">Summary</p>
              <p className="text-gray-600">{result.verdict.investigation_summary}</p>
              {result.verdict.risk_factors.length > 0 && (
                <ul className="mt-2 list-disc list-inside text-xs text-gray-500">
                  {result.verdict.risk_factors.map((f) => (
                    <li key={f}>{f}</li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
