"""Data-quality review explanations for the 53 withheld observations."""
from __future__ import annotations

import json
from typing import Any

import pandas as pd

from .rules import (
    EXPLANATION_RULE_VERSION,
    QUALITY_LIMITATION,
    clean_int,
    describe_quality_reason,
    split_tokens,
)


def build_quality_explanations(
    withheld_obs: pd.DataFrame,
    withheld_features: pd.DataFrame,
    alert_specs: dict[str, dict[str, str]],
    dataset_version: str,
) -> tuple[pd.DataFrame, list[dict[str, Any]], list[dict[str, Any]]]:
    """Build separate quality-review explanations and alerts with zero anomaly ranks."""
    feat_by_id: dict[str, list[dict[str, Any]]] = {}
    for row in withheld_features.sort_values(["id", "feature"], kind="mergesort").to_dict(orient="records"):
        feat_by_id.setdefault(str(row["id"]), []).append(row)

    quality_rows: list[dict[str, Any]] = []
    quality_exp_records: list[dict[str, Any]] = []
    quality_alerts: list[dict[str, Any]] = []
    dq_spec = alert_specs["Data quality"]

    for row in withheld_obs.sort_values("id", kind="mergesort").to_dict(orient="records"):
        obs_id = str(row["id"])
        symbol = str(row["symbol"])
        fy = clean_int(row["fy_end_year"])
        basis = str(row["basis"])
        reason_codes = split_tokens(row.get("review_reasons"))
        withholding_reason = str(row.get("withholding_reason", ""))
        if withholding_reason and withholding_reason not in reason_codes:
            all_codes = [withholding_reason] + reason_codes
        else:
            all_codes = reason_codes

        plain_reasons = [describe_quality_reason(c) for c in reason_codes]
        withheld_feats = split_tokens(row.get("withheld_features"))
        missing_feats = split_tokens(row.get("missing_or_nonfinite_features"))
        missing_src = split_tokens(row.get("missing_source_fields"))
        restricted_src = split_tokens(row.get("restricted_source_fields"))
        invalid_period_src = split_tokens(row.get("invalid_period_fields"))
        unverified_zero_src = split_tokens(row.get("unverified_zero_fields"))
        corr_tokens = sorted(
            set(split_tokens(row.get("correction_id")) + split_tokens(row.get("latest_correction_id")))
        )
        ev_tokens = sorted(
            set(
                split_tokens(row.get("evidence_key"))
                + split_tokens(row.get("latest_evidence_key"))
                + split_tokens(row.get("c3_evidence_keys"))
            )
        )
        ev_url = "" if pd.isna(row.get("evidence_url")) else str(row.get("evidence_url"))

        feat_details = []
        for fr in feat_by_id.get(obs_id, []):
            if not bool(fr.get("eligible", True)):
                feat_details.append(
                    {
                        "feature": str(fr["feature"]),
                        "eligibility_state": str(fr.get("eligibility_state", "")),
                        "review_reasons": split_tokens(fr.get("review_reasons")),
                        "calculation_reason": "" if pd.isna(fr.get("calculation_reason")) else str(fr.get("calculation_reason")),
                    }
                )

        headline = (
            f"Quality review required: {', '.join(withheld_feats) or 'core screening'} withheld "
            f"({', '.join(reason_codes) or withholding_reason})"
        )
        parts = [
            f"{symbol} FY{fy} ({basis}) is withheld from financial anomaly ranking "
            f"(withholding category: {withholding_reason}; affected feature(s): "
            f"{', '.join(withheld_feats) or 'none listed'})."
        ]
        if plain_reasons:
            parts.append("Recorded restrictions: " + "; ".join(plain_reasons) + ".")
        if missing_src:
            parts.append("Missing source fields: " + ", ".join(missing_src) + ".")
        if restricted_src:
            parts.append("Restricted source fields: " + ", ".join(restricted_src) + ".")
        if invalid_period_src:
            parts.append("Invalid period fields: " + ", ".join(invalid_period_src) + ".")
        if unverified_zero_src:
            parts.append("Unverified reported zeros: " + ", ".join(unverified_zero_src) + ".")
        if corr_tokens:
            parts.append("Linked correction record(s): " + ", ".join(corr_tokens) + ".")
        parts.append("Withholding does not confirm an extraction error; resolve source eligibility before screening.")
        interp = " ".join(parts)

        q_row = {
            "explanation_id": f"exp_qual_{obs_id}",
            "id": obs_id,
            "symbol": symbol,
            "fy_end_year": fy,
            "basis": basis,
            "queue_type": "quality_review",
            "anomaly_rank": None,
            "withholding_reason": withholding_reason,
            "review_reason_codes": "|".join(reason_codes),
            "review_reason_descriptions": "; ".join(plain_reasons),
            "withheld_features": "|".join(withheld_feats),
            "missing_or_nonfinite_features": "|".join(missing_feats),
            "missing_source_fields": "|".join(missing_src),
            "restricted_source_fields": "|".join(restricted_src),
            "invalid_period_fields": "|".join(invalid_period_src),
            "unverified_zero_fields": "|".join(unverified_zero_src),
            "review_scope": bool(row.get("review_scope", False)),
            "later_flag": bool(row.get("later", False)),
            "phase0b_pat_change": bool(row.get("phase0b_pat_change", False)),
            "tr_override": bool(row.get("TR_override", False)),
            "correction_ids": "|".join(corr_tokens),
            "supporting_evidence_ids": "|".join(ev_tokens),
            "evidence_url": ev_url,
            "feature_restriction_details_json": json.dumps(feat_details),
            "headline": headline,
            "financial_interpretation": interp,
            "limitations": QUALITY_LIMITATION,
            "core_quality_status": str(row.get("core_quality_status", "withheld_core_review")),
            "dataset_version": dataset_version,
            "explanation_rule_version": EXPLANATION_RULE_VERSION,
        }
        quality_rows.append(q_row)

        quality_exp_records.append(
            {
                "explanation_id": f"exp_qual_{obs_id}",
                "id": obs_id,
                "symbol": symbol,
                "fy_end_year": fy,
                "basis": basis,
                "alert_category": "Data quality",
                "explanation_type": "quality_review",
                "feature_ids": "|".join(withheld_feats),
                "observed_value": None,
                "reference_value": None,
                "numerical_deviation": None,
                "secondary_deviation": None,
                "diff_from_reference_median": None,
                "units": "none",
                "observed_values_json": json.dumps({"withheld_features": withheld_feats}),
                "reference_values_json": json.dumps(
                    {
                        "withholding_reason": withholding_reason,
                        "review_reason_codes": all_codes,
                        "anomaly_rank": None,
                        "feature_restrictions": feat_details,
                    }
                ),
                "is_primary_tail_driver": False,
                "direction": "none",
                "headline": headline,
                "financial_interpretation": interp,
                "supporting_evidence_ids": "|".join(ev_tokens),
                "correction_ids": "|".join(corr_tokens),
                "reference_population_type": "source_quality_gate",
                "reference_n": None,
                "reference_companies": None,
                "reference_first_year": None,
                "reference_last_year": None,
                "applicable_method": "phase_1b_eligibility_gate",
                "model_version": dataset_version,
                "eligibility_status": "quality_withheld_unranked",
                "limitations": QUALITY_LIMITATION,
                "dataset_version": dataset_version,
                "explanation_rule_version": EXPLANATION_RULE_VERSION,
            }
        )

        quality_alerts.append(
            {
                "explanation_id": f"alert_dq_{obs_id}",
                "id": obs_id,
                "symbol": symbol,
                "fy_end_year": fy,
                "basis": basis,
                "alert_category": "Data quality",
                "alert_role": dq_spec["role"],
                "explanation_type": "quality_review_alert",
                "queue_type": "quality_review",
                "feature_ids": "|".join(withheld_feats),
                "observed_values_json": json.dumps({"withheld_features": withheld_feats}),
                "reference_values_json": json.dumps({"review_reason_codes": reason_codes, "anomaly_rank": None}),
                "primary_observed_value": None,
                "primary_reference_value": None,
                "numerical_deviation": None,
                "units": "none",
                "headline": headline,
                "financial_interpretation": interp,
                "supporting_evidence_ids": "|".join(ev_tokens),
                "reference_population_type": "source_quality_gate",
                "applicable_method": "phase_1b_eligibility_gate",
                "model_version": dataset_version,
                "eligibility_status": "quality_withheld_unranked",
                "trigger_rule": "core_eligible == False (separate quality review queue)",
                "history_pattern_type": "quality_or_scope_withheld",
                "limitations": QUALITY_LIMITATION,
                "review_prompt": dq_spec["review_prompt"],
                "dataset_version": dataset_version,
                "explanation_rule_version": EXPLANATION_RULE_VERSION,
            }
        )

    return pd.DataFrame(quality_rows), quality_exp_records, quality_alerts
