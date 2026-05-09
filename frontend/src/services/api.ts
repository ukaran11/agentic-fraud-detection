import axios from "axios";
import type {
  AnalysisResult,
  AnalyticsSummary,
  HealthResponse,
  InvestigationQueueItem,
  TransactionDetail,
  TransactionInput,
} from "@/types/api";

const BASE = "/api/v1";

const http = axios.create({ baseURL: BASE, timeout: 30_000 });

// ─── Transaction endpoints ────────────────────────────────────────────────

export async function analyzeTransaction(
  input: TransactionInput
): Promise<AnalysisResult> {
  const { data } = await http.post<AnalysisResult>("/transaction/analyze", input);
  return data;
}

export async function batchAnalyze(
  inputs: TransactionInput[]
): Promise<AnalysisResult[]> {
  const { data } = await http.post<AnalysisResult[]>("/transaction/batch", inputs);
  return data;
}

export async function getTransaction(id: string): Promise<TransactionDetail> {
  const { data } = await http.get<TransactionDetail>(`/transaction/${id}`);
  return data;
}

export async function getUserTransactions(
  userId: string,
  page = 1,
  limit = 20
): Promise<{ transactions: TransactionDetail[]; total: number; pages: number }> {
  const { data } = await http.get(`/user/${userId}/transactions`, {
    params: { page, limit },
  });
  return data;
}

// ─── Analytics endpoints ──────────────────────────────────────────────────

export async function getAnalyticsSummary(): Promise<AnalyticsSummary> {
  const { data } = await http.get<AnalyticsSummary>("/analytics/summary");
  return data;
}

// ─── Investigation endpoints ──────────────────────────────────────────────

export async function getInvestigationQueue(): Promise<InvestigationQueueItem[]> {
  const { data } = await http.get<InvestigationQueueItem[]>("/investigations/queue");
  return data;
}

export async function resolveInvestigation(
  id: string,
  payload: { analyst_id: string; resolution: string; notes?: string }
): Promise<{ success: boolean }> {
  const { data } = await http.patch(`/investigation/${id}/resolve`, payload);
  return data;
}

// ─── Health endpoint ──────────────────────────────────────────────────────

export async function getHealth(): Promise<HealthResponse> {
  const { data } = await http.get<HealthResponse>("/health");
  return data;
}
