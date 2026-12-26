"""Centralized backend configuration and allowlisted analytical data catalog."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from analytics.config import project_root

API_PREFIX = "/api/v1"
APP_TITLE = "ForensIQ India API"
APP_VERSION = "0.2.0-phase2a"
SUPPORTED_BASES = ("standalone",)
DEFAULT_CORS_ORIGINS = (
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)

# Hardcoded allowlist of analytical Parquet sources (relative to private data root).
# Users cannot supply arbitrary filesystem paths or SQL table names.
@dataclass(frozen=True)
class TableSpec:
    view_name: str
    relative_path: str
    primary_key: tuple[str, ...]
    required_columns: tuple[str, ...]


ANALYTICAL_TABLES: dict[str, TableSpec] = {
    # Phase 1B reusable financial features
    "extended_features": TableSpec(
        "extended_features",
        "analytics/phase_1b/extended_financial_features.parquet",
        ("id",),
        ("id", "symbol", "fy_end_year", "basis", "core_eligible", "sales_growth", "net_margin", "asset_growth", "ocf_assets", "accruals"),
    ),
    # Phase 1C.1 statistical scoring & peer/history context
    "statistical_contributions": TableSpec(
        "statistical_contributions",
        "analytics/phase_1c1/feature_statistical_contributions.parquet",
        ("id", "feature"),
        ("id", "feature", "value", "tail_directional", "z_directional", "peer_reference"),
    ),
    "industry_comparisons": TableSpec(
        "industry_comparisons",
        "analytics/phase_1c1/industry_comparisons.parquet",
        ("id", "feature"),
        ("id", "feature", "peer_reference", "peer_median", "peer_q25", "peer_q75", "peer_fallback_reason"),
    ),
    "historical_indicators": TableSpec(
        "historical_indicators",
        "analytics/phase_1c1/historical_indicators.parquet",
        ("id",),
        ("id", "symbol", "basis", "fy_end_year", "history_status", "prior_consecutive"),
    ),
    # Phase 1C.2 model outputs & research metadata
    "isolation_forest_scores": TableSpec(
        "isolation_forest_scores",
        "analytics/phase_1c2/isolation_forest_scores.parquet",
        ("id",),
        ("id", "if_anomaly_score", "if_rank", "if_top_20"),
    ),
    "ridge_cash_predictions": TableSpec(
        "ridge_cash_predictions",
        "analytics/phase_1c2/ridge_cash_predictions.parquet",
        ("id",),
        ("id", "ridge_prediction_eligible", "actual_cash_yield", "ridge_expected_cash_yield", "ridge_cash_residual", "median_cash_prediction"),
    ),
    "working_capital_context": TableSpec(
        "working_capital_context",
        "analytics/phase_1c2/working_capital_context.parquet",
        ("id",),
        ("id", "receivables_gap_eligible", "inventory_gap_eligible", "both_working_capital_gaps_eligible"),
    ),
    # Phase 1D explainability & application-ready tables
    "observation_summary": TableSpec(
        "observation_summary",
        "analytics/phase_1d/observation_summary.parquet",
        ("id",),
        ("id", "symbol", "company_name", "fy_end_year", "basis", "population_status", "core_eligible", "Tail", "rank", "if_rank", "ridge_prediction_eligible", "dataset_version", "explanation_rule_version"),
    ),
    "enriched_primary_queue": TableSpec(
        "enriched_primary_queue",
        "analytics/phase_1d/enriched_primary_queue.parquet",
        ("id",),
        ("id", "symbol", "fy_end_year", "basis", "Tail", "rank", "tie_start_rank", "tie_count", "tie_group_id", "headline_summary"),
    ),
    "observation_explanations": TableSpec(
        "observation_explanations",
        "analytics/phase_1d/observation_explanations.parquet",
        ("explanation_id",),
        ("explanation_id", "id", "symbol", "fy_end_year", "basis", "explanation_type", "headline", "financial_interpretation", "limitations"),
    ),
    "financial_alerts": TableSpec(
        "financial_alerts",
        "analytics/phase_1d/financial_alerts.parquet",
        ("explanation_id",),
        ("explanation_id", "id", "symbol", "fy_end_year", "basis", "alert_category", "queue_type", "headline"),
    ),
    "investigation_questions": TableSpec(
        "investigation_questions",
        "analytics/phase_1d/investigation_questions.parquet",
        ("question_id",),
        ("question_id", "explanation_id", "id", "alert_category", "question_text", "is_verified_finding"),
    ),
    "observation_evidence_links": TableSpec(
        "observation_evidence_links",
        "analytics/phase_1d/observation_evidence_links.parquet",
        ("evidence_link_id",),
        ("evidence_link_id", "id", "symbol", "fy_end_year", "basis", "field", "input_year", "verification_status", "source_availability_status"),
    ),
    "quality_review_explanations": TableSpec(
        "quality_review_explanations",
        "analytics/phase_1d/quality_review_explanations.parquet",
        ("id",),
        ("id", "symbol", "fy_end_year", "basis", "queue_type", "anomaly_rank", "withholding_reason", "review_reason_codes"),
    ),
    "historical_case_investigations": TableSpec(
        "historical_case_investigations",
        "analytics/phase_1d/historical_case_investigations.parquet",
        ("case_id",),
        ("case_id", "id", "symbol", "fy_end_year", "basis", "case_source_phase", "outcome_category", "in_application_panel", "automatic_new_investigation"),
    ),
}

# Additional allowlisted read-only Parquet/CSV artifacts used by Phase 2B diagnostic,
# data-quality, and research endpoints. Kept separate from core readiness tables so
# the Phase 2A readiness check count (15) stays unchanged.
EXTRA_ANALYTICAL_TABLES: dict[str, TableSpec] = {
    "isolation_forest_diagnostics": TableSpec(
        "isolation_forest_diagnostics",
        "analytics/phase_1c2/isolation_forest_diagnostics.parquet",
        ("id", "feature"),
        ("id", "feature", "observed_value", "training_raw_median", "median_replacement_impact", "diagnostic_only", "financial_identity_warning"),
    ),
    "historical_model_comparison": TableSpec(
        "historical_model_comparison",
        "analytics/phase_1c2/historical_model_comparison.parquet",
        (),
        ("design", "config", "part", "model", "family", "ap", "auc", "r20"),
    ),
    "historical_regression_metrics": TableSpec(
        "historical_regression_metrics",
        "analytics/phase_1c2/historical_regression_metrics.parquet",
        (),
        ("design", "config", "part", "model", "target", "mae", "rmse", "r2"),
    ),
    "historical_feature_configurations": TableSpec(
        "historical_feature_configurations",
        "analytics/phase_1c2/historical_feature_configurations.parquet",
        (),
        ("config", "n", "firms", "version"),
    ),
    "feature_eligibility": TableSpec(
        "feature_eligibility",
        "analytics/phase_1b/feature_eligibility.parquet",
        ("id", "feature"),
        ("id", "feature", "value", "eligible", "eligibility_state", "review_reasons"),
    ),
}

EXTRA_ANALYTICAL_CSVS: dict[str, str] = {
    "feature_coverage": "analytics/phase_1b/feature_coverage.csv",
    "correction_application": "analytics/phase_1b/correction_application.csv",
    "application_cash_evaluation": "analytics/phase_1c2/application_cash_evaluation.csv",
    "model_agreement_summary": "analytics/phase_1c2/model_agreement_summary.csv",
}

REPO_RESEARCH_CSVS: dict[str, str] = {
    "final_model_roles": "feasibility/phase_0c3/results/final_model_roles.csv",
    "remaining_limitations": "feasibility/phase_0c3/results/remaining_limitations.csv",
    "unsupported_features": "feasibility/phase_0c3/results/unsupported_features.csv",
}

REQUIRED_MANIFESTS = {
    "phase_1b_summary": "analytics/phase_1b/validation_summary.json",
    "phase_1c1_summary": "analytics/phase_1c1/validation_summary.json",
    "phase_1c2_summary": "analytics/phase_1c2/validation_summary.json",
    "phase_1d_summary": "analytics/phase_1d/validation_summary.json",
    "phase_1d_manifest": "analytics/phase_1d/output_manifest.json",
}

EXPECTED_SNAPSHOT_COUNTS = {
    "extended_observations": 1082,
    "companies": 335,
    "core_eligible_observations": 1029,
    "reference_only_observations": 412,
    "scored_observations": 617,
    "quality_withheld_observations": 53,
    "isolation_forest_scores": 617,
    "ridge_supported_predictions": 601,
    "ridge_unsupported_predictions": 16,
    "receivables_gap_eligible": 9,
    "inventory_gap_eligible": 12,
    "both_wc_gaps_eligible": 6,
    "both_wc_gaps_core_eligible": 5,
    "historical_case_investigations": 27,
}

APPLICATION_LIMITATIONS = (
    "Educational, retrospective financial anomaly screening prototype for standalone non-financial Indian issuers.",
    "Filing-date availability is not established; scores use a frozen FY2018-2022 reference.",
    "Empirical tail rarity and ML diagnostics do not estimate fraud, default, or credit-risk probabilities or establish causality.",
    "Pooled fallback rows (264) must not be interpreted as industry comparisons.",
    "Out-of-support RidgePlus extrapolations (16) are withheld from operational residual ranking.",
    "Withheld observations (53) enter separate data-quality review without anomaly ranks.",
)


@dataclass(frozen=True)
class Settings:
    data_root: Path
    sqlite_path: Path | None = None
    cors_origins: tuple[str, ...] = DEFAULT_CORS_ORIGINS
    max_page_size: int = 200
    default_page_size: int = 20
    enforce_snapshot_invariants: bool = True

    @property
    def resolved_sqlite_path(self) -> Path:
        if self.sqlite_path is not None:
            return Path(self.sqlite_path).resolve()
        return (self.data_root.resolve() / "app" / "investigations.sqlite3").resolve()


def load_settings(
    data_root: Path | None = None,
    cors_origins: tuple[str, ...] | None = None,
    sqlite_path: Path | None = None,
) -> Settings:
    """Resolve centralized backend settings from environment or defaults."""
    resolved_root = Path(data_root).resolve() if data_root is not None else project_root()
    if sqlite_path is not None:
        resolved_db: Path | None = Path(sqlite_path).resolve()
    else:
        env_db = os.environ.get("FORENSIQ_SQLITE_PATH", "").strip()
        if "\x00" in env_db:
            raise ValueError("Invalid SQLite database path.")
        resolved_db = Path(env_db).resolve() if env_db else None
    if cors_origins is None:
        env_origins = os.environ.get("FORENSIQ_CORS_ORIGINS", "").strip()
        if env_origins:
            parsed = tuple(o.strip() for o in env_origins.split(",") if o.strip())
        else:
            parsed = DEFAULT_CORS_ORIGINS
    else:
        parsed = cors_origins
    return Settings(data_root=resolved_root, sqlite_path=resolved_db, cors_origins=parsed)
