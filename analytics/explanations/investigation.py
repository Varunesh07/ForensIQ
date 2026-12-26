"""Deterministic suggested human investigation questions linked to alerts."""
from __future__ import annotations

from typing import Any

import pandas as pd

from .rules import EXPLANATION_RULE_VERSION

QUESTION_TEMPLATES: dict[tuple[str, str], list[tuple[str, str]]] = {
    ("Earnings quality", "accruals"): [
        ("What explains the divergence between reported profit and operating cash flow?", "Accruals exceed the frozen reference median."),
        ("Did working-capital movements or non-cash items account for most of the gap?", "Distinguish timing from recurring earnings quality."),
    ],
    ("Earnings quality", "net_margin"): [
        ("Did exceptional income or non-operating gains contribute materially to reported profit?", "Separate core operating returns from one-off items."),
        ("Are continuing and discontinued operations separated consistently across periods?", "Check reporting scope consistency."),
    ],
    ("Unusual growth", "sales_growth"): [
        ("Does the annual report explain the unusually high revenue growth?", "Confirm underlying business driver."),
        ("Did an acquisition, disposal, small prior base, or comparative restatement affect comparability?", "Verify year-over-year perimeter."),
    ],
    ("Unusual growth", "asset_growth"): [
        ("Did the company receive substantial new equity funding or debt proceeds?", "Capital raises often expand closing assets."),
        ("Did capital work-in-progress, acquisitions, or fair-value remeasurements drive asset expansion?", "Distinguish operating expansion from balance-sheet events."),
    ],
    ("Weak cash generation", "ocf_assets"): [
        ("Did trade receivables or inventory absorb operating cash during the year?", "Review operating working-capital bridge."),
        ("Did closing equity raises or asset additions depress CFO relative to closing assets?", "Check denominator effects."),
    ],
    ("Weak cash generation", "ocf_assets|sales_growth|asset_growth|net_margin|asset_turnover"): [
        ("What explains the gap between actual CFO/assets and the RidgePlus conditional expectation?", "Investigate specific cash-bridge items."),
        ("Did timing of supplier settlements, tax payments, or customer advances reduce operating cash?", "Distinguish timing from structural cash weakness."),
    ],
    ("Working capital", "tr_gap"): [
        ("Do receivable ageing schedules and post-year-end collections support the receivables balance?", "Assess collection risk objectively."),
        ("Are contract assets, unbilled revenue, or non-current balances separated from current trade receivables?", "Confirm balance-sheet bucket consistency."),
    ],
    ("Working capital", "stock_gap"): [
        ("Is the inventory build supported by firm order books or seasonal procurement?", "Separate growth preparation from slow-moving stock."),
        ("Did inventory valuation policy change between filing editions?", "Check accounting policy comparability."),
    ],
    ("Liquidity", "current_ratio"): [
        ("Did current maturities of debt, lease liabilities, or seasonality reduce the current ratio?", "Evaluate maturity profile."),
    ],
    ("Historical deterioration", "default"): [
        ("Do multi-year statements show persistent operating pressure or a temporary cyclical dip?", "Separate repeated patterns from one-off periods."),
    ],
    ("Multivariate unusualness", "default"): [
        ("Which combination of financial ratios differentiates this observation from the training reference?", "Review Isolation Forest alongside contrary evidence."),
    ],
    ("Data quality", "default"): [
        ("Is the selected financial statement standalone or consolidated, and are units consistent?", "Resolve reporting basis and scale."),
        ("Are comparative financial figures restated across filing editions?", "Check vintage alignment before screening."),
        ("Can missing, restricted, or zero-reported fields be reconciled against the primary filing?", "Confirm source accuracy prior to interpretation."),
    ],
}


def build_investigation_questions(alerts_df: pd.DataFrame, dataset_version: str) -> pd.DataFrame:
    """Generate deterministic investigation questions linked 1-to-many to financial alerts."""
    rows: list[dict[str, Any]] = []
    if alerts_df.empty:
        return pd.DataFrame()

    for alert in alerts_df.sort_values(["id", "explanation_id"], kind="mergesort").to_dict(orient="records"):
        category = str(alert["alert_category"])
        feature_ids = str(alert.get("feature_ids", ""))
        templates = QUESTION_TEMPLATES.get((category, feature_ids))
        if not templates:
            if category == "Working capital":
                key_feat = "tr_gap" if "tr_gap" in feature_ids else "stock_gap"
                templates = QUESTION_TEMPLATES.get((category, key_feat))
        if not templates:
            templates = QUESTION_TEMPLATES.get((category, "default"), [])
        if not templates:
            templates = [(str(alert.get("review_prompt", "Review supporting financial statements.")), "Approved alert category prompt.")]

        for idx, (q_text, q_rationale) in enumerate(templates, start=1):
            rows.append(
                {
                    "question_id": f"q_{alert['explanation_id']}_{idx}",
                    "explanation_id": str(alert["explanation_id"]),
                    "id": str(alert["id"]),
                    "symbol": str(alert["symbol"]),
                    "fy_end_year": int(alert["fy_end_year"]),
                    "basis": str(alert["basis"]),
                    "alert_category": category,
                    "queue_type": str(alert["queue_type"]),
                    "question_order": idx,
                    "question_text": q_text,
                    "question_rationale": q_rationale,
                    "is_verified_finding": False,
                    "dataset_version": dataset_version,
                    "explanation_rule_version": EXPLANATION_RULE_VERSION,
                }
            )
    return pd.DataFrame(rows)
