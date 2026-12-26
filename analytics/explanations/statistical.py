"""Structured statistical tail, Z-score, robust, and peer-context explanations."""
from __future__ import annotations

import json
from typing import Any

import pandas as pd

from .rules import (
    CORE_DIRECTION_LABELS,
    EXPLANATION_RULE_VERSION,
    PEER_FALLBACK_LIMITATION,
    POSITIVE_TAIL_CAUTION,
    STATISTICAL_LIMITATION,
    TIE_POLICY_LIMITATION,
    clean_float,
    clean_int,
    format_feature_value,
    format_percentage_points,
    make_tie_group_id,
    split_tokens,
)


def _direction_word(direction: int | None) -> str:
    if direction == -1:
        return "low"
    if direction == 1:
        return "high"
    return "unknown"


def _peer_limitation(peer_ref: str, fallback_reason: str) -> str:
    if peer_ref == "pooled" or fallback_reason:
        return PEER_FALLBACK_LIMITATION
    return (
        "Industry-specific reference reflects the frozen FY2018-2022 issuer cohort meeting minimum "
        "support (25 observations, 8 distinct companies). Group composition and business cycles still differ."
    )


def build_tie_metadata(ranked_queue: pd.DataFrame) -> pd.DataFrame:
    """Build exact empirical-tail tie-group metadata without altering order or ranks."""
    rows: list[dict[str, Any]] = []
    for row in ranked_queue.to_dict(orient="records"):
        tail = clean_float(row.get("Tail"))
        rank = clean_int(row.get("rank"))
        tie_start = clean_int(row.get("tie_start_rank"))
        tie_count = clean_int(row.get("tie_count"))
        tie_group_id = make_tie_group_id(tie_start, tail)
        if tie_count is not None and tie_count > 1:
            note = (
                f"Rank {rank} shares primary empirical tail score {tail:.6f} with {tie_count} "
                f"observations (tie group {tie_group_id}, starting at rank {tie_start}). "
                f"Within the tie group, observation-ID order is deterministic only."
            )
        else:
            note = (
                f"Rank {rank} has a unique primary empirical tail score of {tail:.6f} "
                f"within the 617 scored candidates."
            )
        rows.append(
            {
                "id": str(row["id"]),
                "rank": rank,
                "Tail": tail,
                "tie_start_rank": tie_start,
                "tie_count": tie_count,
                "tie_group_id": tie_group_id,
                "is_tied": bool(tie_count is not None and tie_count > 1),
                "tie_explanation": note,
            }
        )
    return pd.DataFrame(rows)


def build_statistical_explanations(
    contributions: pd.DataFrame,
    ranked_queue: pd.DataFrame,
    registry: dict[str, dict[str, str]],
    dataset_version: str,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    """Build per-feature statistical and peer-context explanations for all scored candidates.

    Returns:
        (explanation_records, obs_peer_summary, obs_feature_records)
    """
    queue_map = {
        str(r["id"]): {
            "symbol": str(r["symbol"]),
            "fy_end_year": clean_int(r["fy_end_year"]),
            "basis": str(r["basis"]),
            "Tail": clean_float(r["Tail"]),
            "rank": clean_int(r["rank"]),
            "tie_start_rank": clean_int(r["tie_start_rank"]),
            "tie_count": clean_int(r["tie_count"]),
            "partition": str(r.get("partition", "")),
            "scoring_version": str(r.get("scoring_version", "")),
        }
        for r in ranked_queue.to_dict(orient="records")
    }

    records: list[dict[str, Any]] = []
    obs_features: dict[str, list[dict[str, Any]]] = {}
    obs_peer_votes: dict[str, list[str]] = {}

    ordered = contributions.sort_values(["id", "feature"], kind="mergesort")
    for row in ordered.to_dict(orient="records"):
        obs_id = str(row["id"])
        meta = queue_map[obs_id]
        feature = str(row["feature"])
        reg = registry.get(feature, {})
        label = reg.get("label", feature)
        unit = reg.get("units", "fraction")
        formula = reg.get("formula", "")
        direction = clean_int(row.get("direction"))
        dir_label = _direction_word(direction)
        expected_dir = CORE_DIRECTION_LABELS.get(feature, dir_label)

        val = clean_float(row.get("value"))
        ref_mean = clean_float(row.get("reference_mean"))
        ref_sd = clean_float(row.get("z_scale"))
        ref_median = clean_float(row.get("median"))
        ref_q10 = clean_float(row.get("q10"))
        ref_q25 = clean_float(row.get("q25"))
        ref_q75 = clean_float(row.get("q75"))
        ref_q90 = clean_float(row.get("q90"))
        ref_n = clean_int(row.get("reference_n"))
        ref_first = clean_int(row.get("reference_first_year"))
        ref_last = clean_int(row.get("reference_last_year"))

        tail_dir = clean_float(row.get("tail_directional"))
        emp_signed = clean_float(row.get("empirical_signed"))
        z_raw = clean_float(row.get("z"))
        z_dir = clean_float(row.get("z_directional"))
        z_opp = clean_float(row.get("z_opposite"))
        mad_z = clean_float(row.get("mad_z"))
        iqr_dev = clean_float(row.get("iqr_deviation"))
        out_of_range = bool(row.get("out_of_range")) if pd.notna(row.get("out_of_range")) else False
        tie_count_feat = clean_int(row.get("tie_count"))

        is_primary_driver = bool(
            tail_dir is not None
            and meta["Tail"] is not None
            and meta["Tail"] > 0.0
            and abs(tail_dir - meta["Tail"]) <= 1e-12
        )

        # Statistical feature explanation record
        obs_fmt = format_feature_value(feature, val, registry)
        med_fmt = format_feature_value(feature, ref_median, registry)
        q10_fmt = format_feature_value(feature, ref_q10, registry)
        q90_fmt = format_feature_value(feature, ref_q90, registry)
        diff_from_med = (val - ref_median) if (val is not None and ref_median is not None) else None

        if tail_dir is not None and tail_dir > 0.0:
            role_phrase = "Primary empirical tail driver" if is_primary_driver else "Contributing empirical tail signal"
            headline = f"{role_phrase}: {label} ({obs_fmt}, directional tail {tail_dir:.3f})"
            z_part = f"directional Z = {z_dir:.2f}" if z_dir is not None else "directional Z unavailable (degenerate scale)"
            mad_part = f"modified Z = {mad_z:.2f}" if mad_z is not None else "modified Z unavailable"
            iqr_part = f"IQR deviation = {iqr_dev:.2f}" if iqr_dev is not None else "IQR deviation unavailable"
            range_part = " Exceeds the frozen reference min/max range." if out_of_range else ""
            interp = (
                f"{label} ({formula}) is {obs_fmt} versus frozen FY{ref_first}-{ref_last} pooled reference "
                f"median {med_fmt} (10th-90th percentile: {q10_fmt} to {q90_fmt}, n={ref_n}). "
                f"Approved anomaly direction is {expected_dir}; directional empirical tail is {tail_dir:.4f} "
                f"(signed midrank deviation {emp_signed:+.4f}, {tie_count_feat} reference tie(s)), "
                f"{z_part}, {mad_part}, {iqr_part}.{range_part} "
                f"{POSITIVE_TAIL_CAUTION}"
            )
        else:
            headline = f"Within non-adverse side for {label} ({obs_fmt})"
            opp_part = f"opposite-direction Z = {z_opp:.2f}" if z_opp is not None else "opposite-direction Z unavailable"
            interp = (
                f"{label} ({formula}) is {obs_fmt} versus frozen FY{ref_first}-{ref_last} pooled reference "
                f"median {med_fmt} (10th-90th percentile: {q10_fmt} to {q90_fmt}, n={ref_n}). "
                f"Approved anomaly direction is {expected_dir}; directional empirical tail contribution is 0.0000 "
                f"(signed midrank deviation {emp_signed:+.4f}, {opp_part})."
            )

        degeneracy_notes = []
        if bool(row.get("sd_degenerate", False)):
            degeneracy_notes.append("reference SD degenerate; Z suppressed")
        if bool(row.get("mad_fallback", False)):
            degeneracy_notes.append("MAD scale used IQR/1.349 fallback")
        if bool(row.get("mad_degenerate", False)):
            degeneracy_notes.append("modified Z scale degenerate; suppressed")
        if bool(row.get("iqr_degenerate", False)):
            degeneracy_notes.append("IQR scale degenerate; suppressed")
        limitation_text = STATISTICAL_LIMITATION
        if degeneracy_notes:
            limitation_text += " Scale note: " + "; ".join(degeneracy_notes) + "."
        if is_primary_driver and (meta["tie_count"] or 0) > 1:
            limitation_text += " " + TIE_POLICY_LIMITATION

        ev_tokens = sorted(
            set(
                split_tokens(row.get("evidence_key"))
                + split_tokens(row.get("latest_evidence_key"))
                + split_tokens(row.get("c3_evidence_keys"))
            )
        )
        corr_tokens = sorted(
            set(split_tokens(row.get("correction_id")) + split_tokens(row.get("latest_correction_id")))
        )

        observed_payload = {"value": val, "unit": unit, "formula": formula}
        reference_payload = {
            "reference_id": str(row.get("reference_id", "")),
            "reference_n": ref_n,
            "reference_first_year": ref_first,
            "reference_last_year": ref_last,
            "mean": ref_mean,
            "sd": ref_sd,
            "median": ref_median,
            "q10": ref_q10,
            "q25": ref_q25,
            "q75": ref_q75,
            "q90": ref_q90,
            "direction": expected_dir,
            "tail_directional": tail_dir,
            "empirical_signed": emp_signed,
            "z": z_raw,
            "z_directional": z_dir,
            "z_opposite": z_opp,
            "mad_z": mad_z,
            "iqr_deviation": iqr_dev,
            "tie_count_in_reference": tie_count_feat,
            "out_of_range": out_of_range,
            "is_primary_tail_driver": is_primary_driver,
        }

        stat_record = {
            "explanation_id": f"exp_stat_{obs_id}_{feature}",
            "id": obs_id,
            "symbol": meta["symbol"],
            "fy_end_year": meta["fy_end_year"],
            "basis": meta["basis"],
            "alert_category": "",
            "explanation_type": "statistical_feature",
            "feature_ids": feature,
            "observed_value": val,
            "reference_value": ref_median,
            "numerical_deviation": tail_dir,
            "secondary_deviation": z_dir,
            "diff_from_reference_median": diff_from_med,
            "units": unit,
            "observed_values_json": json.dumps(observed_payload),
            "reference_values_json": json.dumps(reference_payload),
            "is_primary_tail_driver": is_primary_driver,
            "direction": expected_dir,
            "headline": headline,
            "financial_interpretation": interp,
            "supporting_evidence_ids": "|".join(ev_tokens),
            "correction_ids": "|".join(corr_tokens),
            "reference_population_type": "pooled_frozen_FY2018_2022",
            "reference_n": ref_n,
            "reference_companies": None,
            "reference_first_year": ref_first,
            "reference_last_year": ref_last,
            "applicable_method": "directional_empirical_tail",
            "model_version": meta["scoring_version"],
            "eligibility_status": str(row.get("quality_status", "provisional_eligible")),
            "limitations": limitation_text,
            "dataset_version": dataset_version,
            "explanation_rule_version": EXPLANATION_RULE_VERSION,
        }
        records.append(stat_record)

        # Peer / industry vs pooled fallback context record
        peer_ref = str(row.get("peer_reference", "pooled"))
        fallback_reason = "" if pd.isna(row.get("peer_fallback_reason")) else str(row.get("peer_fallback_reason"))
        is_industry = peer_ref.startswith("industry:") and not fallback_reason
        peer_pop_type = "industry" if is_industry else "pooled_fallback"
        peer_n = clean_int(row.get("peer_reference_n"))
        peer_firms = clean_int(row.get("peer_reference_companies"))
        peer_first = clean_int(row.get("peer_reference_first_year"))
        peer_last = clean_int(row.get("peer_reference_last_year"))
        ind_rows = clean_int(row.get("industry_rows"))
        ind_firms = clean_int(row.get("industry_companies"))
        peer_med = clean_float(row.get("peer_median"))
        peer_q25 = clean_float(row.get("peer_q25"))
        peer_q75 = clean_float(row.get("peer_q75"))
        peer_pct = clean_float(row.get("peer_mid_percentile"))
        peer_dev = clean_float(row.get("peer_deviation"))
        peer_diff = (val - peer_med) if (val is not None and peer_med is not None) else None

        peer_med_fmt = format_feature_value(feature, peer_med, registry)
        peer_q25_fmt = format_feature_value(feature, peer_q25, registry)
        peer_q75_fmt = format_feature_value(feature, peer_q75, registry)
        peer_diff_fmt = format_percentage_points(peer_diff) if unit == "fraction" else (
            f"{peer_diff:+.2f}" if peer_diff is not None else "unavailable"
        )
        pct_fmt = f"{peer_pct * 100:.1f}th percentile" if peer_pct is not None else "unavailable"

        if is_industry:
            peer_headline = f"Industry peer context for {label}: {obs_fmt} vs peer median {peer_med_fmt}"
            peer_interp = (
                f"{label} is {obs_fmt} ({peer_diff_fmt} from median, {pct_fmt}) relative to the supported "
                f"FY{peer_first}-{peer_last} industry reference ({peer_n} observations, {peer_firms} distinct "
                f"companies; quartiles {peer_q25_fmt} to {peer_q75_fmt}; IQR-scaled deviation "
                f"{f'{peer_dev:+.2f}' if peer_dev is not None else 'unavailable'})."
            )
            peer_ref_id = peer_ref
        else:
            peer_headline = f"Pooled fallback context for {label} (insufficient industry support)"
            peer_interp = (
                f"Industry-specific reference support was unavailable for {label} "
                f"(industry reference has {ind_rows} observation(s) across {ind_firms} distinct company(ies); "
                f"minimum required is 25 observations and 8 companies; reason: {fallback_reason or 'unspecified'}). "
                f"Using the pooled FY{peer_first}-{peer_last} fallback reference (n={peer_n}, {peer_firms} companies), "
                f"observed {label} is {obs_fmt} versus pooled median {peer_med_fmt} ({peer_diff_fmt}, {pct_fmt}; "
                f"quartiles {peer_q25_fmt} to {peer_q75_fmt}). Do not interpret this as an industry comparison."
            )
            peer_ref_id = "pooled"

        peer_payload = {
            "peer_reference": peer_ref_id,
            "peer_population_type": peer_pop_type,
            "industry_rows_available": ind_rows,
            "industry_companies_available": ind_firms,
            "peer_reference_n": peer_n,
            "peer_reference_companies": peer_firms,
            "peer_reference_first_year": peer_first,
            "peer_reference_last_year": peer_last,
            "peer_fallback_reason": fallback_reason,
            "peer_median": peer_med,
            "peer_q25": peer_q25,
            "peer_q75": peer_q75,
            "peer_mid_percentile": peer_pct,
            "peer_deviation_iqr": peer_dev,
            "diff_from_peer_median": peer_diff,
        }

        records.append(
            {
                "explanation_id": f"exp_peer_{obs_id}_{feature}",
                "id": obs_id,
                "symbol": meta["symbol"],
                "fy_end_year": meta["fy_end_year"],
                "basis": meta["basis"],
                "alert_category": "",
                "explanation_type": "industry_context",
                "feature_ids": feature,
                "observed_value": val,
                "reference_value": peer_med,
                "numerical_deviation": peer_dev,
                "secondary_deviation": peer_pct,
                "diff_from_reference_median": peer_diff,
                "units": unit,
                "observed_values_json": json.dumps(observed_payload),
                "reference_values_json": json.dumps(peer_payload),
                "is_primary_tail_driver": False,
                "direction": expected_dir,
                "headline": peer_headline,
                "financial_interpretation": peer_interp,
                "supporting_evidence_ids": "|".join(ev_tokens),
                "correction_ids": "|".join(corr_tokens),
                "reference_population_type": peer_pop_type,
                "reference_n": peer_n,
                "reference_companies": peer_firms,
                "reference_first_year": peer_first,
                "reference_last_year": peer_last,
                "applicable_method": "peer_or_pooled_reference",
                "model_version": meta["scoring_version"],
                "eligibility_status": str(row.get("quality_status", "provisional_eligible")),
                "limitations": _peer_limitation(peer_ref, fallback_reason),
                "dataset_version": dataset_version,
                "explanation_rule_version": EXPLANATION_RULE_VERSION,
            }
        )

        obs_features.setdefault(obs_id, []).append(
            {
                "feature": feature,
                "label": label,
                "value": val,
                "unit": unit,
                "formula": formula,
                "direction": expected_dir,
                "ref_median": ref_median,
                "ref_q10": ref_q10,
                "ref_q90": ref_q90,
                "ref_n": ref_n,
                "tail_directional": tail_dir,
                "empirical_signed": emp_signed,
                "z_directional": z_dir,
                "z_raw": z_raw,
                "mad_z": mad_z,
                "iqr_deviation": iqr_dev,
                "out_of_range": out_of_range,
                "is_primary_tail_driver": is_primary_driver,
                "peer_population_type": peer_pop_type,
                "peer_reference": peer_ref_id,
                "peer_median": peer_med,
                "peer_q25": peer_q25,
                "peer_q75": peer_q75,
                "peer_reference_n": peer_n,
                "peer_reference_companies": peer_firms,
                "peer_reference_first_year": peer_first,
                "peer_reference_last_year": peer_last,
                "peer_fallback_reason": fallback_reason,
                "industry_rows": ind_rows,
                "industry_companies": ind_firms,
                "peer_mid_percentile": peer_pct,
                "peer_deviation": peer_dev,
                "evidence_ids": ev_tokens,
                "correction_ids": corr_tokens,
                "small_base": bool(row.get("small_base", False)),
                "scope_review": bool(row.get("scope_review", False)),
                "input_future": bool(row.get("input_future", False)),
                "unverified_zero": bool(row.get("unverified_zero", False)),
                "review_reasons": "" if pd.isna(row.get("review_reasons")) else str(row.get("review_reasons")),
                "quality_status": str(row.get("quality_status", "")),
            }
        )
        obs_peer_votes.setdefault(obs_id, []).append(peer_pop_type)

    obs_peer_summary: dict[str, dict[str, Any]] = {}
    for obs_id, votes in obs_peer_votes.items():
        all_ind = all(v == "industry" for v in votes)
        any_ind = any(v == "industry" for v in votes)
        status = "industry_supported" if all_ind else ("mixed_fallback" if any_ind else "pooled_fallback")
        obs_peer_summary[obs_id] = {
            "peer_support_status": status,
            "industry_supported_features": sum(1 for v in votes if v == "industry"),
            "pooled_fallback_features": sum(1 for v in votes if v == "pooled_fallback"),
        }

    return records, obs_peer_summary, obs_features
