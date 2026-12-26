"""Deterministic financial alerts, historical context, and working-capital explanations."""
from __future__ import annotations

import json
from typing import Any

import pandas as pd

from .rules import (
    EXPLANATION_RULE_VERSION,
    HISTORY_LIMITATION,
    IF_LIMITATION,
    POSITIVE_TAIL_CAUTION,
    RIDGE_SUPPORTED_LIMITATION,
    STATISTICAL_LIMITATION,
    WC_LIMITATION,
    clean_float,
    clean_int,
    format_feature_value,
    format_multiple,
    format_percentage_points,
    format_ratio_as_pct,
)


def _history_explanation_for_row(row: dict[str, Any], dataset_version: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Build one historical context explanation record and any triggered historical alerts."""
    obs_id = str(row["id"])
    symbol = str(row["symbol"])
    fy = clean_int(row["fy_end_year"])
    basis = str(row["basis"])
    hist_status = str(row.get("history_status", "insufficient_history"))
    prior_consecutive = clean_int(row.get("prior_consecutive")) or 0
    rolling_n = clean_int(row.get("rolling_prior_count")) or 0
    prev_id = "" if pd.isna(row.get("previous_id")) else str(row.get("previous_id"))

    margin_drop = clean_float(row.get("margin_drop"))
    cash_drop = clean_float(row.get("cash_drop"))
    eff_drop = clean_float(row.get("efficiency_drop"))
    liq_drop = clean_float(row.get("liquidity_drop"))
    rep_neg_cash = bool(row["repeated_negative_cash"]) if pd.notna(row.get("repeated_negative_cash")) else False
    rep_pos_acc = bool(row["repeat_positive_accruals"]) if pd.notna(row.get("repeat_positive_accruals")) else False
    consec_margin_dec = bool(row["consecutive_margin_decline"]) if pd.notna(row.get("consecutive_margin_decline")) else False
    rep_top20 = bool(row["repeated_top20_annual_tail"]) if pd.notna(row.get("repeated_top20_annual_tail")) else False
    cash_declines = clean_int(row.get("cash_declines")) or 0
    cash_prior_med = clean_float(row.get("cash_prior_median"))
    cash_below_med = clean_float(row.get("cash_below_median"))
    cash_lower_tail = clean_float(row.get("cash_lower_tail"))
    cash_prior_slope = clean_float(row.get("cash_prior_slope"))
    cash_prior_ewma = clean_float(row.get("cash_prior_ewma"))
    cash_below_ewma = clean_float(row.get("cash_below_ewma"))

    signals: list[str] = []
    if rep_neg_cash:
        signals.append("repeated negative CFO/assets (2 consecutive years)")
    if rep_pos_acc:
        signals.append("repeated positive accruals (2 consecutive years)")
    if consec_margin_dec:
        signals.append(f"year-over-year net margin decline ({format_percentage_points(-margin_drop if margin_drop is not None else None)})")
    if cash_drop is not None and cash_drop > 0:
        signals.append(f"year-over-year CFO/assets decline ({format_percentage_points(-cash_drop)})")
    if eff_drop is not None and eff_drop > 0:
        signals.append(f"year-over-year asset turnover decline ({-eff_drop:+.2f}x)")
    if cash_declines >= 2:
        signals.append(f"{cash_declines} consecutive annual declines in CFO/assets")
    if rep_top20:
        signals.append("repeated annual top-20 empirical tail membership (consecutive years)")

    if hist_status == "insufficient_history":
        pattern_type = "insufficient_history"
        headline = f"Insufficient consecutive history for FY{fy} (single eligible observation)"
        interp = (
            f"No immediately preceding eligible standalone observation exists for {symbol} prior to FY{fy}. "
            f"Single-year observations cannot establish persistence or historical deterioration. "
            f"Missing or withheld years are never interpolated."
        )
    elif hist_status == "adjacent_prior":
        pattern_type = "repeated_pattern" if (rep_neg_cash or rep_pos_acc or rep_top20 or cash_declines >= 2) else (
            "adjacent_change" if signals else "single_year_no_deterioration_flag"
        )
        detail = "; ".join(signals) if signals else "no adverse adjacent-year deterioration flags triggered"
        headline = f"Adjacent-year historical context vs {prev_id} ({prior_consecutive} prior consecutive year(s))"
        interp = (
            f"Compared with immediately preceding eligible observation {prev_id} "
            f"({prior_consecutive} consecutive prior year(s); rolling 3-5 year baseline not yet available): {detail}."
        )
    elif hist_status == "rolling_history":
        pattern_type = "repeated_pattern" if (rep_neg_cash or rep_pos_acc or rep_top20 or cash_declines >= 2) else (
            "rolling_context"
        )
        detail = "; ".join(signals) if signals else "no adjacent-year deterioration flags triggered"
        rolling_note = (
            f" Rolling {rolling_n}-year prior CFO/assets context: median {format_ratio_as_pct(cash_prior_med)}, "
            f"EWMA(0.5) {format_ratio_as_pct(cash_prior_ewma)}, pairwise median slope "
            f"{format_percentage_points(cash_prior_slope)}/yr, share of prior years above current "
            f"{format_ratio_as_pct(cash_lower_tail)}."
        )
        headline = f"Rolling historical context ({rolling_n} prior consecutive years through {prev_id})"
        interp = f"Compared with {prev_id} and {rolling_n} prior consecutive eligible year(s): {detail}.{rolling_note}"
    else:
        pattern_type = "quality_or_scope_withheld"
        headline = f"Historical chain reset (quality or scope withheld for FY{fy})"
        interp = "Historical chain cannot continue across a quality-withheld or scope-restricted observation."

    hist_payload = {
        "history_status": hist_status,
        "pattern_type": pattern_type,
        "prior_consecutive": prior_consecutive,
        "rolling_prior_count": rolling_n,
        "previous_id": prev_id or None,
        "margin_drop": margin_drop,
        "cash_drop": cash_drop,
        "efficiency_drop": eff_drop,
        "liquidity_drop": liq_drop,
        "repeated_negative_cash": rep_neg_cash,
        "repeat_positive_accruals": rep_pos_acc,
        "consecutive_margin_decline": consec_margin_dec,
        "repeated_top20_annual_tail": rep_top20,
        "cash_declines": cash_declines,
        "cash_prior_median": cash_prior_med,
        "cash_below_median": cash_below_med,
        "cash_lower_tail": cash_lower_tail,
        "cash_prior_slope": cash_prior_slope,
        "cash_prior_ewma": cash_prior_ewma,
        "cash_below_ewma": cash_below_ewma,
    }

    hist_record = {
        "explanation_id": f"exp_hist_{obs_id}",
        "id": obs_id,
        "symbol": symbol,
        "fy_end_year": fy,
        "basis": basis,
        "alert_category": "Historical deterioration" if (rep_neg_cash or rep_pos_acc or consec_margin_dec or rep_top20 or cash_declines >= 2 or (cash_drop is not None and cash_drop > 0) or (eff_drop is not None and eff_drop > 0)) else "",
        "explanation_type": "historical_context",
        "feature_ids": "ocf_assets|net_margin|accruals|asset_turnover",
        "observed_value": clean_float(row.get("ocf_assets")),
        "reference_value": cash_prior_med if rolling_n >= 3 else clean_float(row.get("prior_cash")),
        "numerical_deviation": cash_below_med if rolling_n >= 3 else cash_drop,
        "secondary_deviation": margin_drop,
        "diff_from_reference_median": (-cash_below_med) if cash_below_med is not None else None,
        "units": "fraction",
        "observed_values_json": json.dumps(
            {
                "ocf_assets": clean_float(row.get("ocf_assets")),
                "net_margin": clean_float(row.get("net_margin")),
                "accruals": clean_float(row.get("accruals")),
                "asset_turnover": clean_float(row.get("asset_turnover")),
                "current_ratio": clean_float(row.get("current_ratio")),
            }
        ),
        "reference_values_json": json.dumps(hist_payload),
        "is_primary_tail_driver": False,
        "direction": "low",
        "headline": headline,
        "financial_interpretation": interp,
        "supporting_evidence_ids": "",
        "correction_ids": "",
        "reference_population_type": "company_consecutive_history",
        "reference_n": rolling_n if rolling_n >= 3 else prior_consecutive,
        "reference_companies": 1,
        "reference_first_year": (fy - rolling_n) if rolling_n >= 3 else ((fy - 1) if prior_consecutive >= 1 else None),
        "reference_last_year": (fy - 1) if prior_consecutive >= 1 else None,
        "applicable_method": "consecutive_historical_indicators",
        "model_version": str(row.get("scoring_version", "")),
        "eligibility_status": hist_status,
        "limitations": HISTORY_LIMITATION,
        "dataset_version": dataset_version,
        "explanation_rule_version": EXPLANATION_RULE_VERSION,
    }

    hist_alerts: list[dict[str, Any]] = []
    # Trigger deterministic Historical deterioration alerts only from existing approved flags
    if rep_neg_cash:
        hist_alerts.append(
            {
                "alert_key": "repeated_negative_cash",
                "trigger_rule": "repeated_negative_cash == True (prior and current ocf_assets < 0)",
                "history_pattern_type": "repeated_pattern",
                "feature_ids": "ocf_assets",
                "primary_observed_value": clean_float(row.get("ocf_assets")),
                "primary_reference_value": clean_float(row.get("prior_cash")),
                "numerical_deviation": -cash_drop if cash_drop is not None else None,
                "units": "fraction",
                "headline": f"Repeated negative operating cash flow yield ({symbol} FY{fy})",
                "financial_interpretation": (
                    f"CFO/closing assets remained negative for two consecutive eligible years: "
                    f"{format_ratio_as_pct(row.get('prior_cash'))} in {prev_id} and "
                    f"{format_ratio_as_pct(row.get('ocf_assets'))} in FY{fy}. "
                    f"Persistence is descriptive context and does not prove distress or misconduct."
                ),
            }
        )
    if rep_pos_acc:
        hist_alerts.append(
            {
                "alert_key": "repeat_positive_accruals",
                "trigger_rule": "repeat_positive_accruals == True (prior and current accruals > 0)",
                "history_pattern_type": "repeated_pattern",
                "feature_ids": "accruals",
                "primary_observed_value": clean_float(row.get("accruals")),
                "primary_reference_value": None,
                "numerical_deviation": clean_float(row.get("accruals_change")),
                "units": "fraction",
                "headline": f"Repeated positive accruals ratio ({symbol} FY{fy})",
                "financial_interpretation": (
                    f"Accruals remained positive in both {prev_id} and FY{fy} (current accruals "
                    f"{format_ratio_as_pct(row.get('accruals'))}). Repeated profit exceeding operating cash "
                    f"warrants working-capital and non-cash earnings inspection."
                ),
            }
        )
    if rep_top20:
        hist_alerts.append(
            {
                "alert_key": "repeated_top20_annual_tail",
                "trigger_rule": "repeated_top20_annual_tail == True (consecutive annual top-20 tail membership)",
                "history_pattern_type": "repeated_pattern",
                "feature_ids": "sales_growth|net_margin|asset_growth|ocf_assets|accruals",
                "primary_observed_value": clean_float(row.get("Tail")),
                "primary_reference_value": None,
                "numerical_deviation": clean_float(row.get("Tail")),
                "units": "tail_score",
                "headline": f"Persistent annual top-20 statistical tail membership ({symbol} FY{fy})",
                "financial_interpretation": (
                    f"Both {prev_id} and FY{fy} ranked within the annual top-20 primary empirical tail queue "
                    f"against the frozen FY2018-2022 reference. Repeated unusualness is context only, not a "
                    f"mandatory filter or confirmation of weakness."
                ),
            }
        )
    if consec_margin_dec:
        hist_alerts.append(
            {
                "alert_key": "margin_drop",
                "trigger_rule": "consecutive_margin_decline == True (margin_drop > 0 vs adjacent eligible year)",
                "history_pattern_type": "adjacent_decline",
                "feature_ids": "net_margin",
                "primary_observed_value": clean_float(row.get("net_margin")),
                "primary_reference_value": (
                    clean_float(row.get("net_margin")) + margin_drop
                    if (clean_float(row.get("net_margin")) is not None and margin_drop is not None)
                    else None
                ),
                "numerical_deviation": -margin_drop if margin_drop is not None else None,
                "units": "fraction",
                "headline": f"Year-over-year net margin decline ({format_percentage_points(-margin_drop if margin_drop is not None else None)})",
                "financial_interpretation": (
                    f"Net margin moved by {format_percentage_points(-margin_drop if margin_drop is not None else None)} "
                    f"compared with adjacent eligible observation {prev_id} (prior consecutive count: {prior_consecutive})."
                ),
            }
        )
    if cash_drop is not None and cash_drop > 0:
        hist_alerts.append(
            {
                "alert_key": "cash_drop",
                "trigger_rule": "cash_drop > 0 vs adjacent eligible year (and cash_declines count)",
                "history_pattern_type": "repeated_pattern" if cash_declines >= 2 else "adjacent_decline",
                "feature_ids": "ocf_assets",
                "primary_observed_value": clean_float(row.get("ocf_assets")),
                "primary_reference_value": clean_float(row.get("prior_cash")),
                "numerical_deviation": -cash_drop,
                "units": "fraction",
                "headline": (
                    f"Operating cash flow yield decline ({format_percentage_points(-cash_drop)}; "
                    f"{cash_declines} consecutive decline(s))"
                ),
                "financial_interpretation": (
                    f"CFO/closing assets declined by {format_percentage_points(-cash_drop)} from "
                    f"{format_ratio_as_pct(row.get('prior_cash'))} in {prev_id} to "
                    f"{format_ratio_as_pct(row.get('ocf_assets'))} in FY{fy} "
                    f"({cash_declines} consecutive annual decline(s))."
                ),
            }
        )
    if eff_drop is not None and eff_drop > 0:
        prior_to = (
            clean_float(row.get("asset_turnover")) + eff_drop
            if clean_float(row.get("asset_turnover")) is not None
            else None
        )
        hist_alerts.append(
            {
                "alert_key": "efficiency_drop",
                "trigger_rule": "efficiency_drop > 0 (asset_turnover lower than adjacent eligible year)",
                "history_pattern_type": "adjacent_decline",
                "feature_ids": "asset_turnover",
                "primary_observed_value": clean_float(row.get("asset_turnover")),
                "primary_reference_value": prior_to,
                "numerical_deviation": -eff_drop,
                "units": "multiple",
                "headline": f"Year-over-year asset turnover decline ({-eff_drop:+.2f}x)",
                "financial_interpretation": (
                    f"Asset turnover declined from {format_multiple(prior_to)} in {prev_id} to "
                    f"{format_multiple(row.get('asset_turnover'))} in FY{fy}. Check asset expansion, "
                    f"capitalization timing, or revenue changes."
                ),
            }
        )
    return hist_record, hist_alerts


def build_financial_explanations_and_alerts(
    integrated: pd.DataFrame,
    ranked_queue: pd.DataFrame,
    working_capital: pd.DataFrame,
    obs_features: dict[str, list[dict[str, Any]]],
    obs_peer_summary: dict[str, dict[str, Any]],
    if_context_map: dict[str, dict[str, Any]],
    ridge_context_map: dict[str, dict[str, Any]],
    quality_alerts: list[dict[str, Any]],
    alert_specs: dict[str, dict[str, str]],
    registry: dict[str, dict[str, str]],
    dataset_version: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Build financial component explanations (historical, WC, reference-only) and structured alerts."""
    extra_explanations: list[dict[str, Any]] = []
    alerts: list[dict[str, Any]] = []

    wc_map = {str(r["id"]): r for r in working_capital.to_dict(orient="records")}
    queue_order = list(ranked_queue["id"].astype(str))
    queue_rank_map = {
        str(r["id"]): {
            "rank": clean_int(r["rank"]),
            "Tail": clean_float(r["Tail"]),
            "tie_start_rank": clean_int(r["tie_start_rank"]),
            "tie_count": clean_int(r["tie_count"]),
        }
        for r in ranked_queue.to_dict(orient="records")
    }
    int_map = {str(r["id"]): r for r in integrated.to_dict(orient="records")}

    def _add_alert(
        *,
        explanation_id: str,
        row: dict[str, Any],
        category: str,
        explanation_type: str,
        queue_type: str,
        feature_ids: str,
        observed_values: dict[str, Any],
        reference_values: dict[str, Any],
        primary_observed: float | None,
        primary_reference: float | None,
        numerical_deviation: float | None,
        units: str,
        headline: str,
        interpretation: str,
        evidence_ids: str,
        ref_pop_type: str,
        method: str,
        model_version: str,
        eligibility_status: str,
        trigger_rule: str,
        history_pattern_type: str,
        limitations: str,
    ) -> None:
        spec = alert_specs[category]
        alerts.append(
            {
                "explanation_id": explanation_id,
                "id": str(row["id"]),
                "symbol": str(row["symbol"]),
                "fy_end_year": clean_int(row["fy_end_year"]),
                "basis": str(row["basis"]),
                "alert_category": category,
                "alert_role": spec["role"],
                "explanation_type": explanation_type,
                "queue_type": queue_type,
                "feature_ids": feature_ids,
                "observed_values_json": json.dumps(observed_values),
                "reference_values_json": json.dumps(reference_values),
                "primary_observed_value": primary_observed,
                "primary_reference_value": primary_reference,
                "numerical_deviation": numerical_deviation,
                "units": units,
                "headline": headline,
                "financial_interpretation": interpretation,
                "supporting_evidence_ids": evidence_ids,
                "reference_population_type": ref_pop_type,
                "applicable_method": method,
                "model_version": model_version,
                "eligibility_status": eligibility_status,
                "trigger_rule": trigger_rule,
                "history_pattern_type": history_pattern_type,
                "limitations": limitations,
                "review_prompt": spec["review_prompt"],
                "dataset_version": dataset_version,
                "explanation_rule_version": EXPLANATION_RULE_VERSION,
            }
        )

    # 1. Scored candidates (617) — preserve exact primary queue order
    for obs_id in queue_order:
        row = int_map[obs_id]
        feats = {f["feature"]: f for f in obs_features[obs_id]}
        rm = queue_rank_map[obs_id]
        scoring_ver = str(row.get("scoring_version", ""))
        peer_sum = obs_peer_summary[obs_id]
        if_ctx = if_context_map[obs_id]
        rg_ctx = ridge_context_map[obs_id]
        hist_record, hist_alerts = _history_explanation_for_row(row, dataset_version)
        extra_explanations.append(hist_record)

        # Earnings quality (MVP): accruals or net_margin directional tail contribution > 0
        for fname, primary_desc, secondary_desc in (
            ("accruals", "Primary tail driver — elevated accruals", "Above-median accruals"),
            ("net_margin", "Primary tail driver — elevated net profit margin", "Above-median net profit margin"),
        ):
            f = feats[fname]
            if f["tail_directional"] is not None and f["tail_directional"] > 0.0:
                is_primary = bool(f["is_primary_tail_driver"])
                label_desc = primary_desc if is_primary else secondary_desc
                extra_note = (
                    " High profit margin alone does not establish weakness; check exceptional income, "
                    "non-operating items, and revenue perimeter."
                    if fname == "net_margin"
                    else " Positive accruals indicate reported profit exceeded operating cash flow relative to "
                    "average assets; timing differences are not proof of manipulation."
                )
                _add_alert(
                    explanation_id=f"alert_eq_{obs_id}_{fname}",
                    row=row,
                    category="Earnings quality",
                    explanation_type="financial_alert",
                    queue_type="primary_investigation",
                    feature_ids=fname,
                    observed_values={fname: f["value"], "unit": f["unit"]},
                    reference_values={
                        "ref_median": f["ref_median"],
                        "ref_q10": f["ref_q10"],
                        "ref_q90": f["ref_q90"],
                        "tail_directional": f["tail_directional"],
                        "z_directional": f["z_directional"],
                        "is_primary_tail_driver": is_primary,
                    },
                    primary_observed=f["value"],
                    primary_reference=f["ref_median"],
                    numerical_deviation=f["tail_directional"],
                    units=f["unit"],
                    headline=(
                        f"{label_desc}: {format_feature_value(fname, f['value'], registry)} "
                        f"(tail {f['tail_directional']:.3f})"
                    ),
                    interpretation=(
                        f"{f['label']} is {format_feature_value(fname, f['value'], registry)} vs frozen "
                        f"FY2018-2022 median {format_feature_value(fname, f['ref_median'], registry)} "
                        f"(directional tail {f['tail_directional']:.4f}, primary driver: {is_primary})."
                        + extra_note
                    ),
                    evidence_ids="|".join(f["evidence_ids"]),
                    ref_pop_type="pooled_frozen_FY2018_2022",
                    method="directional_empirical_tail",
                    model_version=scoring_ver,
                    eligibility_status=f["quality_status"],
                    trigger_rule=f"{fname}.tail_directional > 0",
                    history_pattern_type=str(json.loads(hist_record["reference_values_json"])["pattern_type"]),
                    limitations=STATISTICAL_LIMITATION + " " + POSITIVE_TAIL_CAUTION,
                )

        # Unusual growth (MVP): sales_growth or asset_growth directional tail contribution > 0
        for fname, primary_desc, secondary_desc in (
            ("sales_growth", "Primary tail driver — high operating revenue growth", "Above-median operating revenue growth"),
            ("asset_growth", "Primary tail driver — high total asset expansion", "Above-median total asset expansion"),
        ):
            f = feats[fname]
            if f["tail_directional"] is not None and f["tail_directional"] > 0.0:
                is_primary = bool(f["is_primary_tail_driver"])
                label_desc = primary_desc if is_primary else secondary_desc
                extra_note = (
                    " High revenue growth may reflect organic expansion, acquisitions, low prior-year base, "
                    "or comparative restatement; do not automatically interpret as deterioration."
                    if fname == "sales_growth"
                    else " Large asset expansion can reflect capital raises, construction in progress, "
                    "acquisitions, or fair-value changes rather than operating weakness."
                )
                _add_alert(
                    explanation_id=f"alert_ug_{obs_id}_{fname}",
                    row=row,
                    category="Unusual growth",
                    explanation_type="financial_alert",
                    queue_type="primary_investigation",
                    feature_ids=fname,
                    observed_values={fname: f["value"], "unit": f["unit"]},
                    reference_values={
                        "ref_median": f["ref_median"],
                        "ref_q10": f["ref_q10"],
                        "ref_q90": f["ref_q90"],
                        "tail_directional": f["tail_directional"],
                        "z_directional": f["z_directional"],
                        "is_primary_tail_driver": is_primary,
                    },
                    primary_observed=f["value"],
                    primary_reference=f["ref_median"],
                    numerical_deviation=f["tail_directional"],
                    units=f["unit"],
                    headline=(
                        f"{label_desc}: {format_feature_value(fname, f['value'], registry)} "
                        f"(tail {f['tail_directional']:.3f})"
                    ),
                    interpretation=(
                        f"{f['label']} is {format_feature_value(fname, f['value'], registry)} vs frozen "
                        f"FY2018-2022 median {format_feature_value(fname, f['ref_median'], registry)} "
                        f"(directional tail {f['tail_directional']:.4f}, primary driver: {is_primary})."
                        + extra_note
                    ),
                    evidence_ids="|".join(f["evidence_ids"]),
                    ref_pop_type="pooled_frozen_FY2018_2022",
                    method="directional_empirical_tail",
                    model_version=scoring_ver,
                    eligibility_status=f["quality_status"],
                    trigger_rule=f"{fname}.tail_directional > 0",
                    history_pattern_type=str(json.loads(hist_record["reference_values_json"])["pattern_type"]),
                    limitations=STATISTICAL_LIMITATION + " " + POSITIVE_TAIL_CAUTION,
                )

        # Weak cash generation (MVP): low ocf_assets tail OR negative supported RidgePlus residual
        f_ocf = feats["ocf_assets"]
        if f_ocf["tail_directional"] is not None and f_ocf["tail_directional"] > 0.0:
            _add_alert(
                explanation_id=f"alert_wcash_tail_{obs_id}",
                row=row,
                category="Weak cash generation",
                explanation_type="financial_alert",
                queue_type="primary_investigation",
                feature_ids="ocf_assets",
                observed_values={"ocf_assets": f_ocf["value"], "unit": f_ocf["unit"]},
                reference_values={
                    "ref_median": f_ocf["ref_median"],
                    "ref_q10": f_ocf["ref_q10"],
                    "tail_directional": f_ocf["tail_directional"],
                    "z_directional": f_ocf["z_directional"],
                    "is_primary_tail_driver": bool(f_ocf["is_primary_tail_driver"]),
                },
                primary_observed=f_ocf["value"],
                primary_reference=f_ocf["ref_median"],
                numerical_deviation=f_ocf["tail_directional"],
                units="fraction",
                headline=(
                    f"{'Primary tail driver — low' if f_ocf['is_primary_tail_driver'] else 'Below-median'} "
                    f"operating cash flow yield: {format_ratio_as_pct(f_ocf['value'])} "
                    f"(lower tail {f_ocf['tail_directional']:.3f})"
                ),
                interpretation=(
                    f"CFO/closing assets is {format_ratio_as_pct(f_ocf['value'])} vs frozen FY2018-2022 "
                    f"median {format_ratio_as_pct(f_ocf['ref_median'])} (directional lower tail "
                    f"{f_ocf['tail_directional']:.4f}). Review working-capital movements, capital raises "
                    f"inflating closing assets, and cash conversion."
                ),
                evidence_ids="|".join(f_ocf["evidence_ids"]),
                ref_pop_type="pooled_frozen_FY2018_2022",
                method="directional_empirical_tail",
                model_version=scoring_ver,
                eligibility_status=f_ocf["quality_status"],
                trigger_rule="ocf_assets.tail_directional > 0 (lower tail)",
                history_pattern_type=str(json.loads(hist_record["reference_values_json"])["pattern_type"]),
                limitations=STATISTICAL_LIMITATION,
            )

        if rg_ctx["ridge_prediction_eligible"] and rg_ctx["ridge_cash_residual"] is not None and rg_ctx["ridge_cash_residual"] < 0:
            _add_alert(
                explanation_id=f"alert_wcash_ridge_{obs_id}",
                row=row,
                category="Weak cash generation",
                explanation_type="financial_alert",
                queue_type="primary_investigation",
                feature_ids="ocf_assets|sales_growth|asset_growth|net_margin|asset_turnover",
                observed_values={"actual_cash_yield": rg_ctx["actual_cash_yield"]},
                reference_values={
                    "ridge_expected_cash_yield": rg_ctx["ridge_expected_cash_yield"],
                    "ridge_cash_residual": rg_ctx["ridge_cash_residual"],
                    "ridge_weak_cash_rank": rg_ctx["ridge_weak_cash_rank"],
                    "median_cash_prediction": rg_ctx["median_cash_prediction"],
                    "median_cash_residual": rg_ctx["median_cash_residual"],
                },
                primary_observed=rg_ctx["actual_cash_yield"],
                primary_reference=rg_ctx["ridge_expected_cash_yield"],
                numerical_deviation=rg_ctx["ridge_cash_residual"],
                units="fraction",
                headline=(
                    f"Cash yield below RidgePlus conditional expectation "
                    f"({format_percentage_points(rg_ctx['ridge_cash_residual'])})"
                ),
                interpretation=(
                    f"Reported CFO/closing assets ({format_ratio_as_pct(rg_ctx['actual_cash_yield'])}) is "
                    f"{format_percentage_points(rg_ctx['ridge_cash_residual'])} below the RidgePlus "
                    f"conditional expectation ({format_ratio_as_pct(rg_ctx['ridge_expected_cash_yield'])}; "
                    f"weak-cash residual rank {rg_ctx['ridge_weak_cash_rank']} of 601 supported rows). "
                    f"Frozen training median comparator is {format_ratio_as_pct(rg_ctx['median_cash_prediction'])}."
                ),
                evidence_ids="",
                ref_pop_type="frozen_training_FY2018_2022",
                method="RidgePlus_cash",
                model_version=rg_ctx["ridge_model_version"],
                eligibility_status="supported_in_training_envelope",
                trigger_rule="ridge_prediction_eligible == True and ridge_cash_residual < 0",
                history_pattern_type=str(json.loads(hist_record["reference_values_json"])["pattern_type"]),
                limitations=RIDGE_SUPPORTED_LIMITATION,
            )

        # Historical deterioration (MVP conditional) — exact existing flags
        for ha in hist_alerts:
            _add_alert(
                explanation_id=f"alert_hist_{obs_id}_{ha['alert_key']}",
                row=row,
                category="Historical deterioration",
                explanation_type="historical_alert",
                queue_type="primary_investigation",
                feature_ids=ha["feature_ids"],
                observed_values={"value": ha["primary_observed_value"]},
                reference_values={"reference": ha["primary_reference_value"], "previous_id": row.get("previous_id")},
                primary_observed=ha["primary_observed_value"],
                primary_reference=ha["primary_reference_value"],
                numerical_deviation=ha["numerical_deviation"],
                units=ha["units"],
                headline=ha["headline"],
                interpretation=ha["financial_interpretation"],
                evidence_ids="",
                ref_pop_type="company_consecutive_history",
                method="consecutive_historical_indicators",
                model_version=scoring_ver,
                eligibility_status=str(row.get("history_status", "")),
                trigger_rule=ha["trigger_rule"],
                history_pattern_type=ha["history_pattern_type"],
                limitations=HISTORY_LIMITATION,
            )

        # Liquidity (Optional): only when adjacent prior eligible current_ratio exists and declined
        liq_drop = clean_float(row.get("liquidity_drop"))
        cur_ratio = clean_float(row.get("current_ratio"))
        if liq_drop is not None and liq_drop > 0 and cur_ratio is not None:
            prior_cr = cur_ratio + liq_drop
            _add_alert(
                explanation_id=f"alert_liq_{obs_id}",
                row=row,
                category="Liquidity",
                explanation_type="contextual_alert",
                queue_type="primary_investigation",
                feature_ids="current_ratio",
                observed_values={"current_ratio": cur_ratio},
                reference_values={"prior_current_ratio": prior_cr, "previous_id": row.get("previous_id")},
                primary_observed=cur_ratio,
                primary_reference=prior_cr,
                numerical_deviation=-liq_drop,
                units="multiple",
                headline=f"Current ratio declined vs prior eligible year ({format_multiple(cur_ratio)} vs {format_multiple(prior_cr)})",
                interpretation=(
                    f"Optional contextual signal: current ratio moved from {format_multiple(prior_cr)} in "
                    f"{row.get('previous_id')} to {format_multiple(cur_ratio)} in FY{clean_int(row['fy_end_year'])} "
                    f"({-liq_drop:+.2f}x). No liquidity cutoff or debt-service claim is implied."
                ),
                evidence_ids="",
                ref_pop_type="company_consecutive_history",
                method="adjacent_eligible_current_ratio",
                model_version=scoring_ver,
                eligibility_status="optional_contextual",
                trigger_rule="liquidity_drop > 0 (eligible adjacent current_ratio decline; optional)",
                history_pattern_type="adjacent_decline",
                limitations="Optional contextual comparison only; seasonality, held-for-sale assets, and maturity scope apply. Not a debt or solvency measure.",
            )

        # Multivariate unusualness (Experimental): IF top-20 (default review budget)
        if if_ctx["if_top_20"]:
            _add_alert(
                explanation_id=f"alert_if_{obs_id}",
                row=row,
                category="Multivariate unusualness",
                explanation_type="experimental_ml_alert",
                queue_type="secondary_ml_diagnostic",
                feature_ids="sales_growth|net_margin|asset_growth|ocf_assets|accruals",
                observed_values={"if_anomaly_score": if_ctx["if_anomaly_score"]},
                reference_values={
                    "if_rank": if_ctx["if_rank"],
                    "stat_rank": rm["rank"],
                    "agreement_20": if_ctx["agreement_20"],
                    "top_shift_features": if_ctx["top_shift_features"],
                },
                primary_observed=if_ctx["if_anomaly_score"],
                primary_reference=None,
                numerical_deviation=if_ctx["if_anomaly_score"],
                units="anomaly_score",
                headline=f"Isolation Forest top-20 novelty (IF rank {if_ctx['if_rank']}; {if_ctx['agreement_20']})",
                interpretation=(
                    f"Experimental secondary diagnostic: signed Isolation Forest ranks this observation "
                    f"#{if_ctx['if_rank']} (anomaly score {if_ctx['if_anomaly_score']:.4f}), with top-20 "
                    f"agreement status '{if_ctx['agreement_20']}' vs primary statistical rank #{rm['rank']}."
                    + (
                        f" Largest non-causal median-replacement shifts: {if_ctx['top_shift_summary']}."
                        if if_ctx["top_shift_summary"]
                        else ""
                    )
                ),
                evidence_ids="",
                ref_pop_type="frozen_training_FY2018_2022",
                method="IF_signed",
                model_version=if_ctx["if_model_version"],
                eligibility_status="experimental_only",
                trigger_rule="if_top_20 == True (default review budget 20; experimental view)",
                history_pattern_type=str(json.loads(hist_record["reference_values_json"])["pattern_type"]),
                limitations=IF_LIMITATION,
            )

        # Working capital (MVP conditional): strictly gated by Phase 0C.3 eligibility!
        wc_row = wc_map.get(obs_id)
        if wc_row is not None:
            for elig_col, gap_col, growth_col, label_wc in (
                ("receivables_gap_eligible", "tr_gap", "receivables_growth", "Trade receivables growth gap"),
                ("inventory_gap_eligible", "stock_gap", "inventory_growth", "Inventory growth gap"),
            ):
                if bool(wc_row.get(elig_col, False)):
                    gap_val = clean_float(wc_row.get(gap_col))
                    sg_val = clean_float(row.get("sales_growth"))
                    bal_g = clean_float(row.get(growth_col))
                    if gap_val is not None:
                        wc_exp_id = f"exp_wc_{obs_id}_{gap_col}"
                        dir_phrase = "outpaced operating sales growth" if gap_val > 0 else "grew below or in line with operating sales"
                        extra_explanations.append(
                            {
                                "explanation_id": wc_exp_id,
                                "id": obs_id,
                                "symbol": str(row["symbol"]),
                                "fy_end_year": clean_int(row["fy_end_year"]),
                                "basis": str(row["basis"]),
                                "alert_category": "Working capital" if gap_val > 0 else "",
                                "explanation_type": "working_capital",
                                "feature_ids": f"{gap_col}|{growth_col}|sales_growth",
                                "observed_value": gap_val,
                                "reference_value": sg_val,
                                "numerical_deviation": gap_val,
                                "secondary_deviation": bal_g,
                                "diff_from_reference_median": None,
                                "units": "fraction",
                                "observed_values_json": json.dumps(
                                    {gap_col: gap_val, growth_col: bal_g, "sales_growth": sg_val}
                                ),
                                "reference_values_json": json.dumps(
                                    {
                                        "elig_flag": elig_col,
                                        "receivables_gap_eligible": bool(wc_row.get("receivables_gap_eligible", False)),
                                        "inventory_gap_eligible": bool(wc_row.get("inventory_gap_eligible", False)),
                                        "both_working_capital_gaps_eligible": bool(wc_row.get("both_working_capital_gaps_eligible", False)),
                                    }
                                ),
                                "is_primary_tail_driver": False,
                                "direction": "high",
                                "headline": f"Evidence-supported {label_wc}: {format_percentage_points(gap_val)}",
                                "financial_interpretation": (
                                    f"{label_wc} passed the four-input common-edition evidence gate. "
                                    f"Balance growth ({format_ratio_as_pct(bal_g)}) {dir_phrase} "
                                    f"({format_ratio_as_pct(sg_val)}), producing a gap of "
                                    f"{format_percentage_points(gap_val)}."
                                ),
                                "supporting_evidence_ids": "",
                                "correction_ids": "",
                                "reference_population_type": "company_common_edition_sales_growth",
                                "reference_n": 1,
                                "reference_companies": 1,
                                "reference_first_year": clean_int(row["fy_end_year"]) - 1,
                                "reference_last_year": clean_int(row["fy_end_year"]),
                                "applicable_method": "working_capital_gap_evidence_gated",
                                "model_version": dataset_version,
                                "eligibility_status": "evidence_gated_eligible",
                                "limitations": WC_LIMITATION,
                                "dataset_version": dataset_version,
                                "explanation_rule_version": EXPLANATION_RULE_VERSION,
                            }
                        )
                        if gap_val > 0:
                            _add_alert(
                                explanation_id=f"alert_wc_{obs_id}_{gap_col}",
                                row=row,
                                category="Working capital",
                                explanation_type="working_capital_alert",
                                queue_type="primary_investigation",
                                feature_ids=f"{gap_col}|{growth_col}|sales_growth",
                                observed_values={gap_col: gap_val, growth_col: bal_g, "sales_growth": sg_val},
                                reference_values={"comparison_basis": "same_edition_sales_growth", "eligible": True},
                                primary_observed=gap_val,
                                primary_reference=0.0,
                                numerical_deviation=gap_val,
                                units="fraction",
                                headline=f"Positive evidence-supported {label_wc}: {format_percentage_points(gap_val)}",
                                interpretation=(
                                    f"Balance growth ({format_ratio_as_pct(bal_g)}) exceeded comparable operating "
                                    f"sales growth ({format_ratio_as_pct(sg_val)}) by {format_percentage_points(gap_val)} "
                                    f"on verified common-edition inputs. Review ageing, collections, or operating cycle."
                                ),
                                evidence_ids="",
                                ref_pop_type="company_common_edition_sales_growth",
                                method="working_capital_gap_evidence_gated",
                                model_version=dataset_version,
                                eligibility_status="evidence_gated_eligible",
                                trigger_rule=f"{elig_col} == True and {gap_col} > 0",
                                history_pattern_type=str(json.loads(hist_record["reference_values_json"])["pattern_type"]),
                                limitations=WC_LIMITATION,
                            )

    # 2. Check evidence-gated working-capital rows NOT in primary queue (e.g., reference_only or quality_withheld)
    queue_set = set(queue_order)
    for obs_id, wc_row in sorted(wc_map.items()):
        if obs_id in queue_set:
            continue
        row = int_map[obs_id]
        pop_status = str(row.get("population_status", ""))
        for elig_col, gap_col, growth_col, label_wc in (
            ("receivables_gap_eligible", "tr_gap", "receivables_growth", "Trade receivables growth gap"),
            ("inventory_gap_eligible", "stock_gap", "inventory_growth", "Inventory growth gap"),
        ):
            if bool(wc_row.get(elig_col, False)):
                gap_val = clean_float(wc_row.get(gap_col))
                sg_val = clean_float(row.get("sales_growth"))
                bal_g = clean_float(row.get(growth_col))
                if gap_val is not None:
                    extra_explanations.append(
                        {
                            "explanation_id": f"exp_wc_{obs_id}_{gap_col}",
                            "id": obs_id,
                            "symbol": str(row["symbol"]),
                            "fy_end_year": clean_int(row["fy_end_year"]),
                            "basis": str(row["basis"]),
                            "alert_category": "",
                            "explanation_type": "working_capital",
                            "feature_ids": f"{gap_col}|{growth_col}|sales_growth",
                            "observed_value": gap_val,
                            "reference_value": sg_val,
                            "numerical_deviation": gap_val,
                            "secondary_deviation": bal_g,
                            "diff_from_reference_median": None,
                            "units": "fraction",
                            "observed_values_json": json.dumps(
                                {gap_col: gap_val, growth_col: bal_g, "sales_growth": sg_val}
                            ),
                            "reference_values_json": json.dumps(
                                {"elig_flag": elig_col, "population_status": pop_status}
                            ),
                            "is_primary_tail_driver": False,
                            "direction": "high",
                            "headline": f"Evidence-supported {label_wc} ({pop_status}): {format_percentage_points(gap_val)}",
                            "financial_interpretation": (
                                f"{label_wc} passed the four-input common-edition evidence gate "
                                f"(balance growth {format_ratio_as_pct(bal_g)}, sales growth "
                                f"{format_ratio_as_pct(sg_val)}, gap {format_percentage_points(gap_val)}). "
                                f"Observation status is '{pop_status}'; no primary investigation rank is assigned."
                            ),
                            "supporting_evidence_ids": "",
                            "correction_ids": "",
                            "reference_population_type": "company_common_edition_sales_growth",
                            "reference_n": 1,
                            "reference_companies": 1,
                            "reference_first_year": clean_int(row["fy_end_year"]) - 1,
                            "reference_last_year": clean_int(row["fy_end_year"]),
                            "applicable_method": "working_capital_gap_evidence_gated",
                            "model_version": dataset_version,
                            "eligibility_status": "evidence_gated_eligible_non_ranked",
                            "limitations": WC_LIMITATION,
                            "dataset_version": dataset_version,
                            "explanation_rule_version": EXPLANATION_RULE_VERSION,
                        }
                    )

    # 3. Reference-only observations (412) — explicit coverage, NO investigation rank
    ref_rows = integrated.loc[integrated["population_status"].eq("reference_only")].sort_values("id", kind="mergesort")
    for row in ref_rows.to_dict(orient="records"):
        obs_id = str(row["id"])
        extra_explanations.append(
            {
                "explanation_id": f"exp_ref_{obs_id}",
                "id": obs_id,
                "symbol": str(row["symbol"]),
                "fy_end_year": clean_int(row["fy_end_year"]),
                "basis": str(row["basis"]),
                "alert_category": "",
                "explanation_type": "reference_only",
                "feature_ids": "sales_growth|net_margin|asset_growth|ocf_assets|accruals",
                "observed_value": None,
                "reference_value": None,
                "numerical_deviation": None,
                "secondary_deviation": None,
                "diff_from_reference_median": None,
                "units": "none",
                "observed_values_json": json.dumps(
                    {
                        f: clean_float(row.get(f))
                        for f in ("sales_growth", "net_margin", "asset_growth", "ocf_assets", "accruals")
                    }
                ),
                "reference_values_json": json.dumps(
                    {
                        "population_status": "reference_only",
                        "rank": None,
                        "reference_id": str(row.get("model_reference_id", "")),
                    }
                ),
                "is_primary_tail_driver": False,
                "direction": "none",
                "headline": f"Frozen FY2018-2022 training-reference observation ({obs_id}; unranked)",
                "financial_interpretation": (
                    f"This standalone FY{clean_int(row['fy_end_year'])} observation belongs to the frozen "
                    f"FY2018-2022 training reference population (n=412) used to parameterize statistical "
                    f"references, Isolation Forest, and RidgePlus. It is intentionally unranked and excluded "
                    f"from the later-year investigation queue to preserve chronological isolation."
                ),
                "supporting_evidence_ids": "",
                "correction_ids": "",
                "reference_population_type": "frozen_training_FY2018_2022",
                "reference_n": 412,
                "reference_companies": 201,
                "reference_first_year": 2018,
                "reference_last_year": 2022,
                "applicable_method": "frozen_reference_only",
                "model_version": str(row.get("model_version", "")),
                "eligibility_status": "reference_only_unranked",
                "limitations": "Training-reference member only; never assign an investigation rank.",
                "dataset_version": dataset_version,
                "explanation_rule_version": EXPLANATION_RULE_VERSION,
            }
        )

    # 4. Separate Data quality alerts (53 withheld observations, zero anomaly rank)
    alerts.extend(quality_alerts)
    return extra_explanations, alerts
