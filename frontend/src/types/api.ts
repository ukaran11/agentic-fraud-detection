// ─── API types for the Fraud Detection backend ─────────────────────────────

export interface TransactionInput {
  user_id: string;
  merchant_id: string;
  amount: number;
  merchant_category: "grocery" | "gas" | "restaurant" | "electronics" | "travel";
  transaction_timestamp: string;
  card_present: boolean;
  is_international: boolean;
  user_avg_transaction?: number;
  user_max_transaction?: number;
  merchant_fraud_rate?: number;
  location_match?: boolean;
  time_since_last_transaction?: number;
  transaction_velocity_1hr?: number;
  merchant_latitude?: number;
  merchant_longitude?: number;
  user_last_latitude?: number;
  user_last_longitude?: number;
}

export type RiskLevel = "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
export type RecommendedAction = "APPROVE" | "REVIEW" | "BLOCK";
export type InvestigationDepth = "NONE" | "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
export type TransactionStatus = "pending" | "approved" | "blocked" | "under_review";

export interface Verdict {
  risk_level: RiskLevel;
  recommended_action: RecommendedAction;
  confidence: number;
  risk_factors: string[];
  matched_patterns: string[];
  investigation_summary: string;
}

export interface AnalysisResult {
  transaction_id: string;
  ml_score: number;
  is_fraud: boolean;
  investigation_depth: InvestigationDepth;
  verdict: Verdict | null;
  action_taken: RecommendedAction;
  top_features: Record<string, number>;
  processing_time_ms: number;
  timestamp: string;
}

export interface TransactionDetail {
  transaction_id: string;
  user_id: string;
  merchant_id: string;
  amount: number;
  status: TransactionStatus;
  ml_fraud_score: number | null;
  created_at: string;
  investigation: {
    id: string;
    risk_level: RiskLevel;
    verdict_summary: string;
    action_taken: RecommendedAction;
    risk_factors: string[];
    matched_patterns: string[];
    created_at: string;
    resolved_at: string | null;
    resolved_by: string | null;
  } | null;
}

export interface AnalyticsSummary {
  total_transactions_today: number;
  flagged_count: number;
  blocked_count: number;
  fraud_rate_percent: number;
  top_risk_merchants: Array<{
    merchant_id: string;
    fraud_case_count: number;
    fraud_rate: number;
  }>;
  avg_investigation_time_ms: number;
}

export interface InvestigationQueueItem {
  transaction_id: string;
  user_id: string;
  merchant_id: string;
  amount: number;
  ml_score: number;
  risk_level: RiskLevel;
  investigation_summary: string;
  created_at: string;
}

export interface HealthResponse {
  status: "healthy" | "degraded";
  ml_model_loaded: boolean;
  database_connected: boolean;
  knowledge_base_ready: boolean;
  version: string;
}
