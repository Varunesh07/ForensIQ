"""Authoritative explanation constants, formatting helpers, and rule metadata."""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import pandas as pd

EXPLANATION_RULE_VERSION = "phase_1d_explanations_v1"

CORE_DIRECTION_LABELS = {
    "sales_growth": "high",
    "net_margin": "high",
    "asset_growth": "high",
    "ocf_assets": "low",
    "accruals": "high",
}

CORE_FEATURE_ORDER = (
    "sales_growth",
    "net_margin",
    "asset_growth",
    "ocf_assets",
    "accruals",
)

STATISTICAL_LIMITATION = (
    "Empirical tail rarity measures deviation from the frozen FY2018-2022 standalone reference, "
    "not fraud probability, default risk, or confirmed financial distress. Filing-date availability "
    "is not established; scoring is retrospective."
)

POSITIVE_TAIL_CAUTION = (
    "A high-tail value is statistically unusual and warrants review; by itself it does not establish "
    "adverse performance or accounting error."
)

TIE_POLICY_LIMITATION = (
    "Observations sharing the same primary empirical tail score have equivalent measured primary rarity. "
    "Observation-ID ordering within a tie group is deterministic for review capacity only and does not "
    "indicate higher or lower financial severity."
)

PEER_FALLBACK_LIMITATION = (
    "Sufficient industry-specific reference support (at least 25 observations and 8 distinct companies "
    "in FY2018-2022) was unavailable; the pooled FY2018-2022 reference is used instead and must not be "
    "interpreted as an industry comparison."
)

IF_LIMITATION = (
    "Signed Isolation Forest is an experimental secondary novelty diagnostic with no reserved primary "
    "queue slots. Median-replacement score shifts measure sensitivity of the fixed fitted forest and "
    "may violate financial identities; they are not causal feature importance or proof of misconduct."
)

RIDGE_SUPPORTED_LIMITATION = (
    "RidgePlus estimates conditional operating cash flow yield relative to the FY2018-2022 training "
    "relationship (not a future cash flow forecast). Residual gaps leave substantial unexplained "
    "variation and do not prove earnings manipulation."
)

RIDGE_UNSUPPORTED_LIMITATION = (
    "One or more predictors fall outside the FY2018-2022 training envelope. The raw RidgePlus "
    "extrapolation is withheld from operational expected cash yield and residual ranking."
)

WC_LIMITATION = (
    "Working-capital growth gaps require common-edition verification of all four balance and revenue "
    "inputs. No Huber working-capital regression prediction is generated for operational screening."
)

HISTORY_LIMITATION = (
    "Historical indicators require consecutive eligible standalone fiscal observations and reset at "
    "gaps, scope reviews, or quality holds. Future observations are never used to explain earlier years."
)

QUALITY_LIMITATION = (
    "Withheld observations are routed to separate data-quality review without an anomaly rank. "
    "Withholding reflects an eligibility or evidence restriction and does not by itself confirm an "
    "extraction error."
)

ALERT_CATEGORY_SPECS = {
    "Earnings quality": {
        "role": "MVP",
        "driver": "Accruals and margin",
        "reference": "Training midrank and Z",
        "review_prompt": "Reconcile annual PAT with cash and unusual gains",
    },
    "Unusual growth": {
        "role": "MVP",
        "driver": "Operating sales or assets",
        "reference": "Prior comparable base and historical scale",
        "review_prompt": "Check business perimeter and capital events",
    },
    "Weak cash generation": {
        "role": "MVP",
        "driver": "CFO to assets",
        "reference": "Ridge fitted and median",
        "review_prompt": "What explains the cash bridge",
    },
    "Working capital": {
        "role": "MVP conditional",
        "driver": "Receivable or inventory gap",
        "reference": "Applicable comparable sales growth",
        "review_prompt": "Check ageing and operating cycle",
    },
    "Liquidity": {
        "role": "Optional",
        "driver": "Current ratio",
        "reference": "Prior eligible ratio",
        "review_prompt": "Check liability maturity and seasonality",
    },
    "Historical deterioration": {
        "role": "MVP conditional",
        "driver": "Declines and repeated negative cash",
        "reference": "Consecutive company observations",
        "review_prompt": "Has weakness persisted or worsened",
    },
    "Multivariate unusualness": {
        "role": "Experimental",
        "driver": "Signed IF",
        "reference": "Training feature medians",
        "review_prompt": "Inspect feature combinations and contrary evidence",
    },
    "Data quality": {
        "role": "MVP separate queue",
        "driver": "Missing or incompatible evidence",
        "reference": "Original filing and edition",
        "review_prompt": "Resolve units buckets perimeter and source availability",
    },
}

ALERT_CATEGORIES = tuple(ALERT_CATEGORY_SPECS.keys())

QUALITY_REASON_LABELS = {
    "later_input": "Uses a financial input flagged as later-period or revised/comparative repair (later=True)",
    "scope_review": "Observation is flagged for financial statement scope review",
    "small_denominator": "Calculation denominator falls below the 0.1% of closing assets small-base threshold",
    "edition_conflict": "Conflicting values exist across filing editions or reporting vintages",
    "field_quality": "One or more required source fields carry field-quality eligibility restrictions",
    "missing_input": "One or more required financial statement inputs are missing",
    "reported_zero_review": "A reported zero value requires source-label verification",
    "C3_receivables_review": "Receivables line carries a Phase 0C.3 hold pending independent review",
    "working_capital_evidence": "Common-edition four-input working-capital evidence gate is not satisfied",
    "core_quality_gate": "One or more of the five core screening features failed eligibility gates",
    "nonfinite_core_or_reference_unavailable": "Core values are non-finite or no frozen reference is available",
}

OUTCOME_STATUS_NORMALIZATION = {
    "Valid unusual financial behaviour": "valid_unusual",
    "Financially valid but unusual": "valid_unusual",
    "Explained exceptional business event": "explained_exceptional",
    "Explained by a legitimate business event": "explained_exceptional",
    "Confirmed extraction or reporting inconsistency": "source_or_scope_issue",
    "Confirmed extraction error": "source_or_scope_issue",
    "Potential financial concern requiring further investigation": "further_investigation",
    "Inconclusive due to insufficient evidence": "inconclusive",
}


def load_alert_categories(repo_root: Path) -> dict[str, dict[str, str]]:
    """Load and verify approved alert category contract from Phase 0C.3."""
    path = repo_root / "feasibility" / "phase_0c3" / "results" / "final_alert_categories.csv"
    if not path.is_file():
        return dict(ALERT_CATEGORY_SPECS)
    df = pd.read_csv(path)
    loaded: dict[str, dict[str, str]] = {}
    for row in df.itertuples(index=False):
        loaded[str(row.category)] = {
            "role": str(row.role),
            "driver": str(row.driver),
            "reference": str(row.reference),
            "review_prompt": str(row.review_prompt),
        }
    if set(loaded.keys()) != set(ALERT_CATEGORY_SPECS.keys()):
        raise ValueError(
            f"Approved alert categories changed: expected {sorted(ALERT_CATEGORY_SPECS)}, got {sorted(loaded)}"
        )
    return loaded


def load_feature_registry(root: Path) -> dict[str, dict[str, str]]:
    """Load authoritative feature metadata from Phase 1B feature_registry.csv."""
    path = root / "analytics" / "phase_1b" / "feature_registry.csv"
    if not path.is_file():
        raise FileNotFoundError(f"Missing Phase 1B feature registry: {path}")
    df = pd.read_csv(path)
    registry: dict[str, dict[str, str]] = {}
    for row in df.to_dict(orient="records"):
        key = str(row["feature"])
        registry[key] = {k: ("" if pd.isna(v) else str(v)) for k, v in row.items()}
    missing = set(CORE_FEATURE_ORDER) - set(registry)
    if missing:
        raise ValueError(f"Feature registry missing core definitions: {sorted(missing)}")
    return registry


def clean_float(value: Any) -> float | None:
    """Return finite float or None; never convert unavailable values to zero."""
    if value is None:
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    return num if math.isfinite(num) else None


def clean_int(value: Any) -> int | None:
    """Return int or None for missing values."""
    num = clean_float(value)
    return int(round(num)) if num is not None else None


def format_ratio_as_pct(value: Any, decimals: int = 1) -> str:
    """Format a fraction ratio as a percentage string for prose display."""
    num = clean_float(value)
    if num is None:
        return "unavailable"
    return f"{num * 100:.{decimals}f}%"


def format_percentage_points(value: Any, decimals: int = 1) -> str:
    """Format a difference of fraction ratios explicitly in percentage points (pp)."""
    num = clean_float(value)
    if num is None:
        return "unavailable"
    return f"{num * 100:+.{decimals}f} pp"


def format_multiple(value: Any, decimals: int = 2) -> str:
    """Format a dimensionless multiple (e.g. current ratio, asset turnover)."""
    num = clean_float(value)
    if num is None:
        return "unavailable"
    return f"{num:.{decimals}f}x"


def format_crore(value: Any, decimals: int = 2) -> str:
    """Format an INR crore amount honestly."""
    num = clean_float(value)
    if num is None:
        return "unavailable"
    return f"INR {num:,.{decimals}f} crore"


def format_feature_value(feature: str, value: Any, registry: dict[str, dict[str, str]]) -> str:
    """Format a feature value using the unit defined in the Phase 1B registry."""
    unit = registry.get(feature, {}).get("units", "fraction")
    if unit == "fraction":
        return format_ratio_as_pct(value)
    if unit == "multiple":
        return format_multiple(value)
    if unit == "days":
        num = clean_float(value)
        return "unavailable" if num is None else f"{num:.1f} days"
    num = clean_float(value)
    return "unavailable" if num is None else f"{num:.4f}"


def describe_quality_reason(code: str) -> str:
    """Translate a Phase 1B reason token into plain language without inventing causes."""
    token = code.strip()
    if not token:
        return ""
    return QUALITY_REASON_LABELS.get(token, f"Eligibility restriction recorded as '{token}'")


def split_tokens(value: Any) -> list[str]:
    """Split pipe-delimited string tokens deterministically."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return []
    text = str(value).strip()
    if not text:
        return []
    return sorted({tok.strip() for tok in text.split("|") if tok.strip()})


def make_tie_group_id(tie_start_rank: int | None, tail_score: float | None) -> str:
    """Deterministic tie-group identifier from original statistical rank and score."""
    if tie_start_rank is None or tail_score is None:
        return ""
    return f"tail_r{tie_start_rank}_{tail_score:.6f}"
