"""Structured Isolation Forest and RidgePlus conditional cash explanation builders."""
from __future__ import annotations

import json
from typing import Any

import pandas as pd

from .rules import (
    EXPLANATION_RULE_VERSION,
    IF_LIMITATION,
    RIDGE_SUPPORTED_LIMITATION,
    RIDGE_UNSUPPORTED_LIMITATION,
    clean_float,
    clean_int,
    format_feature_value,
    format_percentage_points,
    format_ratio_as_pct,
    split_tokens,
)


def build_model_explanations(
    if_scores: pd.DataFrame,
    if_diagnostics: pd.DataFrame,
    ridge_preds: pd.DataFrame,
    agreement: pd.DataFrame,
    ranked_queue: pd.DataFrame,
    registry: dict[str, dict[str, str]],
    model_metadata: list[dict[str, Any]],
    dataset_version: str,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """Build non-causal IF novelty and conditional RidgePlus cash explanations."""
    meta_by_id = {str(m["model_id"]): m for m in model_metadata}
    if_meta = meta_by_id.get("IF_signed", {})
    ridge_meta = meta_by_id.get("RidgePlus_cash", {})

    stat_ranks = {
        str(r["id"]): {
            "stat_rank": clean_int(r["rank"]),
            "Tail": clean_float(r["Tail"]),
            "tie_count": clean_int(r["tie_count"]),
        }
        for r in ranked_queue.to_dict(orient="records")
    }
    ag_map = {str(r["id"]): r for r in agreement.to_dict(orient="records")}

    diag_by_id: dict[str, list[dict[str, Any]]] = {}
    for row in if_diagnostics.sort_values(["id", "feature"], kind="mergesort").to_dict(orient="records"):
        diag_by_id.setdefault(str(row["id"]), []).append(row)

    records: list[dict[str, Any]] = []
    if_context_map: dict[str, dict[str, Any]] = {}
    ridge_context_map: dict[str, dict[str, Any]] = {}

    for row in if_scores.sort_values("id", kind="mergesort").to_dict(orient="records"):
        obs_id = str(row["id"])
        sr = stat_ranks[obs_id]
        ag = ag_map[obs_id]
        if_rank = clean_int(row["if_rank"])
        if_score = clean_float(row["if_anomaly_score"])
        if_raw = clean_float(row["if_raw_score"])
        if_tie = clean_int(row["if_tie_count"])
        ag20 = str(ag.get("agreement_20", ""))
        ag50 = str(ag.get("agreement_50", ""))
        rank_diff = (sr["stat_rank"] - if_rank) if (sr["stat_rank"] is not None and if_rank is not None) else None

        feat_diags = diag_by_id.get(obs_id, [])
        sorted_diags = sorted(
            feat_diags,
            key=lambda d: (-(clean_float(d.get("median_replacement_impact")) or -9e9), str(d.get("feature", ""))),
        )
        top_shifts = []
        for d in sorted_diags[:3]:
            imp = clean_float(d.get("median_replacement_impact"))
            fname = str(d.get("feature", ""))
            flabel = registry.get(fname, {}).get("label", fname)
            if imp is not None and imp > 0:
                top_shifts.append(f"{flabel} ({imp:+.4f})")

        ag_phrase = {
            "both": "prioritized in top-20 by both primary statistical tail and Isolation Forest",
            "statistical_only": "prioritized in top-20 mainly by primary statistical tail",
            "isolation_only": "prioritized in top-20 mainly by Isolation Forest",
            "neither": "outside both top-20 queues",
        }.get(ag20, ag20)

        shift_text = (
            " Largest positive median-replacement score shifts (non-causal sensitivity only): "
            + ", ".join(top_shifts)
            + "."
            if top_shifts
            else " No positive median-replacement score shift was recorded."
        )
        interp = (
            f"Signed Isolation Forest novelty score is {if_score:.4f} (raw score_samples {if_raw:.4f}; "
            f"independent IF rank {if_rank}, {if_tie} tie(s)), compared with fixed primary statistical "
            f"rank {sr['stat_rank']} ({ag_phrase}).{shift_text} "
            f"Replacing individual ratios with FY{if_meta.get('training_first_fy', 2018)}-"
            f"{if_meta.get('training_last_fy', 2022)} reference medians may violate accounting identities; "
            f"these shifts are diagnostic sensitivity only, not causal importance."
        )

        if_payload = {
            "if_raw_score": if_raw,
            "if_anomaly_score": if_score,
            "if_rank": if_rank,
            "if_tie_count": if_tie,
            "stat_rank": sr["stat_rank"],
            "rank_difference_stat_minus_if": rank_diff,
            "if_top_5": bool(row["if_top_5"]),
            "if_top_10": bool(row["if_top_10"]),
            "if_top_20": bool(row["if_top_20"]),
            "if_top_50": bool(row["if_top_50"]),
            "agreement_5": str(ag.get("agreement_5", "")),
            "agreement_10": str(ag.get("agreement_10", "")),
            "agreement_20": ag20,
            "agreement_50": ag50,
            "feature_configuration": str(row.get("if_feature_configuration", "")),
            "training_observations": if_meta.get("training_observations"),
            "training_companies": if_meta.get("training_companies"),
            "random_seed": if_meta.get("random_seed"),
        }

        records.append(
            {
                "explanation_id": f"exp_if_{obs_id}",
                "id": obs_id,
                "symbol": str(row["symbol"]),
                "fy_end_year": clean_int(row["fy_end_year"]),
                "basis": str(row["basis"]),
                "alert_category": "Multivariate unusualness" if bool(row["if_top_20"]) else "",
                "explanation_type": "isolation_forest",
                "feature_ids": "|".join(if_meta.get("feature_order", [])),
                "observed_value": if_score,
                "reference_value": None,
                "numerical_deviation": if_score,
                "secondary_deviation": float(rank_diff) if rank_diff is not None else None,
                "diff_from_reference_median": None,
                "units": "anomaly_score",
                "observed_values_json": json.dumps({"if_anomaly_score": if_score, "if_raw_score": if_raw}),
                "reference_values_json": json.dumps(if_payload),
                "is_primary_tail_driver": False,
                "direction": "high",
                "headline": (
                    f"Isolation Forest novelty rank {if_rank} (score {if_score:.4f}; top-20 agreement: {ag20})"
                ),
                "financial_interpretation": interp,
                "supporting_evidence_ids": "",
                "correction_ids": "",
                "reference_population_type": "frozen_training_FY2018_2022",
                "reference_n": clean_int(if_meta.get("training_observations")),
                "reference_companies": clean_int(if_meta.get("training_companies")),
                "reference_first_year": clean_int(if_meta.get("training_first_fy")),
                "reference_last_year": clean_int(if_meta.get("training_last_fy")),
                "applicable_method": "IF_signed",
                "model_version": str(row.get("if_model_version", "")),
                "eligibility_status": "experimental_diagnostic_eligible",
                "limitations": IF_LIMITATION,
                "dataset_version": dataset_version,
                "explanation_rule_version": EXPLANATION_RULE_VERSION,
            }
        )

        # Store per-feature median-replacement diagnostics clearly as non-causal diagnostic records
        for d in feat_diags:
            fname = str(d["feature"])
            flabel = registry.get(fname, {}).get("label", fname)
            obs_v = clean_float(d.get("observed_value"))
            med_v = clean_float(d.get("training_raw_median"))
            orig_s = clean_float(d.get("original_anomaly_score"))
            repl_s = clean_float(d.get("replacement_anomaly_score"))
            imp = clean_float(d.get("median_replacement_impact"))
            direction_effect = "higher" if (imp is not None and imp > 0) else ("lower" if (imp is not None and imp < 0) else "unchanged")
            records.append(
                {
                    "explanation_id": f"exp_if_feat_{obs_id}_{fname}",
                    "id": obs_id,
                    "symbol": str(row["symbol"]),
                    "fy_end_year": clean_int(row["fy_end_year"]),
                    "basis": str(row["basis"]),
                    "alert_category": "",
                    "explanation_type": "isolation_forest_feature",
                    "feature_ids": fname,
                    "observed_value": obs_v,
                    "reference_value": med_v,
                    "numerical_deviation": imp,
                    "secondary_deviation": repl_s,
                    "diff_from_reference_median": (obs_v - med_v) if (obs_v is not None and med_v is not None) else None,
                    "units": registry.get(fname, {}).get("units", "fraction"),
                    "observed_values_json": json.dumps(
                        {"observed_value": obs_v, "original_anomaly_score": orig_s}
                    ),
                    "reference_values_json": json.dumps(
                        {
                            "training_raw_median": med_v,
                            "replacement_anomaly_score": repl_s,
                            "median_replacement_impact": imp,
                            "diagnostic_only": True,
                            "financial_identity_warning": True,
                        }
                    ),
                    "is_primary_tail_driver": False,
                    "direction": direction_effect,
                    "headline": f"IF median-replacement sensitivity for {flabel}: {imp:+.4f}" if imp is not None else f"IF median-replacement sensitivity unavailable for {flabel}",
                    "financial_interpretation": (
                        f"Replacing {flabel} ({format_feature_value(fname, obs_v, registry)}) with its frozen "
                        f"training median ({format_feature_value(fname, med_v, registry)}) moves the fixed "
                        f"Isolation Forest anomaly score from {orig_s:.4f} to {repl_s:.4f} (shift {imp:+.4f}). "
                        f"This is a non-causal sensitivity diagnostic and may break financial identities."
                    ),
                    "supporting_evidence_ids": "",
                    "correction_ids": "",
                    "reference_population_type": "frozen_training_FY2018_2022",
                    "reference_n": clean_int(if_meta.get("training_observations")),
                    "reference_companies": clean_int(if_meta.get("training_companies")),
                    "reference_first_year": clean_int(if_meta.get("training_first_fy")),
                    "reference_last_year": clean_int(if_meta.get("training_last_fy")),
                    "applicable_method": "IF_signed_median_replacement",
                    "model_version": str(d.get("model_version", "")),
                    "eligibility_status": "diagnostic_only",
                    "limitations": IF_LIMITATION,
                    "dataset_version": dataset_version,
                    "explanation_rule_version": EXPLANATION_RULE_VERSION,
                }
            )

        if_context_map[obs_id] = {
            "if_anomaly_score": if_score,
            "if_raw_score": if_raw,
            "if_rank": if_rank,
            "if_tie_count": if_tie,
            "if_top_20": bool(row["if_top_20"]),
            "agreement_5": str(ag.get("agreement_5", "")),
            "agreement_10": str(ag.get("agreement_10", "")),
            "agreement_20": ag20,
            "agreement_50": ag50,
            "if_model_version": str(row.get("if_model_version", "")),
            "top_shift_features": [str(d["feature"]) for d in sorted_diags[:3] if (clean_float(d.get("median_replacement_impact")) or 0) > 0],
            "top_shift_summary": ", ".join(top_shifts),
        }

    # RidgePlus conditional cash flow explanations (and explicit out-of-support withholding)
    for row in ridge_preds.sort_values("id", kind="mergesort").to_dict(orient="records"):
        obs_id = str(row["id"])
        actual = clean_float(row.get("actual_cash_yield"))
        expected = clean_float(row.get("ridge_expected_cash_yield"))
        residual = clean_float(row.get("ridge_cash_residual"))
        weak_score = clean_float(row.get("ridge_weak_cash_score"))
        weak_rank = clean_int(row.get("ridge_weak_cash_rank"))
        med_pred = clean_float(row.get("median_cash_prediction"))
        med_res = clean_float(row.get("median_cash_residual"))
        eligible = bool(row.get("ridge_prediction_eligible", False))
        within_support = bool(row.get("ridge_within_training_support", False))
        reason = str(row.get("ridge_eligibility_reason", ""))
        unsupported_preds = split_tokens(row.get("ridge_unsupported_predictors"))
        predictor_cfg = str(row.get("ridge_predictor_configuration", ""))
        ridge_ver = str(row.get("ridge_model_version", ""))

        if eligible and within_support:
            if residual is not None and residual < 0:
                headline = (
                    f"Operating cash yield below RidgePlus conditional expectation "
                    f"({format_ratio_as_pct(actual)} vs {format_ratio_as_pct(expected)}, "
                    f"{format_percentage_points(residual)})"
                )
                interp = (
                    f"Reported CFO/closing assets is {format_ratio_as_pct(actual)}, which is "
                    f"{format_percentage_points(residual)} below the RidgePlus conditional expectation of "
                    f"{format_ratio_as_pct(expected)} (weak-cash residual rank {weak_rank} of 601 supported "
                    f"observations; predictors: {predictor_cfg}). Separately, the frozen training median "
                    f"comparator is {format_ratio_as_pct(med_pred)} (actual minus median: "
                    f"{format_percentage_points(med_res)}). This comparison motivates a cash-bridge review "
                    f"and is not a future cash flow forecast or proof of manipulation."
                )
            else:
                headline = (
                    f"Operating cash yield at or above RidgePlus conditional expectation "
                    f"({format_ratio_as_pct(actual)} vs {format_ratio_as_pct(expected)}, "
                    f"{format_percentage_points(residual)})"
                )
                interp = (
                    f"Reported CFO/closing assets is {format_ratio_as_pct(actual)}, which is "
                    f"{format_percentage_points(residual)} relative to the RidgePlus conditional expectation "
                    f"of {format_ratio_as_pct(expected)} (weak-cash residual rank {weak_rank} of 601 supported "
                    f"observations; predictors: {predictor_cfg}). Separately, the frozen training median "
                    f"comparator is {format_ratio_as_pct(med_pred)} (actual minus median: "
                    f"{format_percentage_points(med_res)}). This is a retrospective conditional fit, not a "
                    f"future cash flow forecast."
                )
            limitation = RIDGE_SUPPORTED_LIMITATION
            elig_status = "supported_in_training_envelope"
            obs_ref_val = expected
            obs_dev = residual
        else:
            # NEVER surface raw extrapolation as an operational expected value!
            expected = None
            residual = None
            weak_score = None
            weak_rank = None
            unsupported_text = ", ".join(unsupported_preds) if unsupported_preds else "unspecified predictor(s)"
            headline = (
                f"RidgePlus cash expectation withheld (out of training support: {unsupported_text})"
            )
            interp = (
                f"Operational RidgePlus expected cash yield and residual ranking are withheld because "
                f"{unsupported_text} fall outside the FY{ridge_meta.get('training_first_fy', 2018)}-"
                f"{ridge_meta.get('training_last_fy', 2022)} training predictor envelope "
                f"(recorded reason: {reason}). Reported CFO/closing assets is {format_ratio_as_pct(actual)}. "
                f"Separately, the frozen training median comparator remains available at "
                f"{format_ratio_as_pct(med_pred)} (actual minus median: {format_percentage_points(med_res)}). "
                f"Raw model extrapolations are suppressed from operational interpretation."
            )
            limitation = RIDGE_UNSUPPORTED_LIMITATION
            elig_status = "withheld_outside_training_support"
            obs_ref_val = None
            obs_dev = None

        ridge_payload = {
            "actual_cash_yield": actual,
            "ridge_expected_cash_yield": expected,
            "ridge_cash_residual": residual,
            "ridge_weak_cash_score": weak_score,
            "ridge_weak_cash_rank": weak_rank,
            "ridge_within_training_support": within_support,
            "ridge_prediction_eligible": eligible,
            "ridge_eligibility_reason": reason,
            "ridge_unsupported_predictors": unsupported_preds,
            "predictor_configuration": predictor_cfg,
            "median_cash_prediction": med_pred,
            "median_cash_residual": med_res,
            "median_weak_cash_score": clean_float(row.get("median_weak_cash_score")),
            "training_observations": ridge_meta.get("training_observations"),
            "training_companies": ridge_meta.get("training_companies"),
            "alpha": ridge_meta.get("hyperparameters", {}).get("alpha"),
        }

        records.append(
            {
                "explanation_id": f"exp_ridge_{obs_id}",
                "id": obs_id,
                "symbol": str(row["symbol"]),
                "fy_end_year": clean_int(row["fy_end_year"]),
                "basis": str(row["basis"]),
                "alert_category": "Weak cash generation" if (eligible and residual is not None and residual < 0) else "",
                "explanation_type": "ridge_cash",
                "feature_ids": "|".join(ridge_meta.get("feature_order", [])),
                "observed_value": actual,
                "reference_value": obs_ref_val,
                "numerical_deviation": obs_dev,
                "secondary_deviation": med_res,
                "diff_from_reference_median": med_res,
                "units": "fraction",
                "observed_values_json": json.dumps({"ocf_assets": actual}),
                "reference_values_json": json.dumps(ridge_payload),
                "is_primary_tail_driver": False,
                "direction": "low",
                "headline": headline,
                "financial_interpretation": interp,
                "supporting_evidence_ids": "",
                "correction_ids": "",
                "reference_population_type": "frozen_training_FY2018_2022",
                "reference_n": clean_int(ridge_meta.get("training_observations")),
                "reference_companies": clean_int(ridge_meta.get("training_companies")),
                "reference_first_year": clean_int(ridge_meta.get("training_first_fy")),
                "reference_last_year": clean_int(ridge_meta.get("training_last_fy")),
                "applicable_method": "RidgePlus_cash" if eligible else "RidgePlus_cash_withheld_median_only",
                "model_version": ridge_ver,
                "eligibility_status": elig_status,
                "limitations": limitation,
                "dataset_version": dataset_version,
                "explanation_rule_version": EXPLANATION_RULE_VERSION,
            }
        )

        ridge_context_map[obs_id] = {
            "actual_cash_yield": actual,
            "ridge_expected_cash_yield": expected,
            "ridge_cash_residual": residual,
            "ridge_weak_cash_score": weak_score,
            "ridge_weak_cash_rank": weak_rank,
            "ridge_prediction_eligible": eligible,
            "ridge_within_training_support": within_support,
            "ridge_eligibility_reason": reason,
            "ridge_unsupported_predictors": unsupported_preds,
            "median_cash_prediction": med_pred,
            "median_cash_residual": med_res,
            "ridge_model_version": ridge_ver,
            "predictor_configuration": predictor_cfg,
        }

    return records, if_context_map, ridge_context_map
