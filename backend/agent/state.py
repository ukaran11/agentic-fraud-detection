from __future__ import annotations

from typing import Any, Dict, List, Optional, TypedDict


class InvestigationState(TypedDict):
    # Input
    transaction: Dict[str, Any]
    ml_score: float
    shap_values: Dict[str, float]

    # Investigation control
    investigation_depth: str  # MEDIUM | HIGH | CRITICAL

    # Tool outputs
    history_analysis: Optional[Dict[str, Any]]
    merchant_reputation: Optional[Dict[str, Any]]
    location_feasibility: Optional[Dict[str, Any]]
    matched_patterns: Optional[List[Dict[str, Any]]]

    # Verdict
    verdict: Optional[Dict[str, Any]]

    # Outcome
    action_taken: Optional[str]
    investigation_duration_ms: int

    # Database session (runtime only, not serialised)
    db_session: Optional[Any]
    chromadb_path: Optional[str]

    # Error
    error: Optional[str]
