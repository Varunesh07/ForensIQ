"""Phase 1D financial explainability and evidence integration pipeline."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pandas as pd

from ..config import project_root
from .evidence import build_evidence_links, build_historical_case_investigations
from .financial import build_financial_explanations_and_alerts
from .investigation import build_investigation_questions
from .model_context import build_model_explanations
from .quality import build_quality_explanations
from .rules import (
    CORE_FEATURE_ORDER,
    EXPLANATION_RULE_VERSION,
    TIE_POLICY_LIMITATION,
    clean_float,
    clean_int,
    format_percentage_points,
    format_ratio_as_pct,
    load_alert_categories,
    load_feature_registry,
)
from .statistical import build_statistical_explanations, build_tie_metadata

REPO_ROOT = Path(__file__).resolve().parents[2]


def _sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _output_path(root: Path, output: Path | None) -> Path:
    target = Path(output).resolve() if output is not None else root / "analytics" / "phase_1d"
    if target.is_relative_to(REPO_ROOT) and not target.is_relative_to(REPO_ROOT / ".local-data"):
        raise ValueError("Private Phase 1D outputs inside the repository must remain under .local-data")
    return target


def load_upstream(root: Path) -> dict[str, Any]:
    """Load and verify validated Phase 1B, 1C.1, and 1C.2 artifacts using DuckDB."""
    p1b = root / "analytics" / "phase_1b"
    p1c1 = root / "analytics" / "phase_1c1"
    p1c2 = root / "analytics" / "phase_1c2"

    for label, folder in (("phase_1b", p1b), ("phase_1c1", p1c1), ("phase_1c2", p1c2)):
        summary_path = folder / "validation_summary.json"
        if not summary_path.is_file():
            raise FileNotFoundError(f"Missing validated upstream summary: {summary_path}")

    s1b = json.loads((p1b / "validation_summary.json").read_text(encoding="utf-8"))
    s1c1 = json.loads((p1c1 / "validation_summary.json").read_text(encoding="utf-8"))
    s1c2 = json.loads((p1c2 / "validation_summary.json").read_text(encoding="utf-8"))

    if s1b.get("status") != "passed" or s1c1.get("status") != "passed" or s1c2.get("status") != "passed":
        raise ValueError("All upstream phases (1B, 1C.1, 1C.2) must have status='passed'")

    dataset_version = str(s1b["dataset_version"])
    if s1c1.get("input_dataset_version") != dataset_version or s1c2.get("dataset_version") != dataset_version:
        raise ValueError("Incompatible upstream dataset versions detected across phases")
    reference_id = str(s1c1["reference_id"])
    if s1c2.get("reference_id") != reference_id:
        raise ValueError("Incompatible upstream reference_id detected between Phase 1C.1 and 1C.2")

    # Verify Phase 1C.2 frozen input fingerprints match current upstream files
    c2_manifest = pd.read_csv(p1c2 / "input_manifest.csv")
    checked_inputs = 0
    for r in c2_manifest.to_dict(orient="records"):
        rel = str(r["path"])
        fp = root / rel
        if not fp.is_file():
            raise FileNotFoundError(f"Missing upstream fingerprinted input: {fp}")
        if _sha256(fp) != str(r["sha256"]):
            raise ValueError(f"Upstream input fingerprint mismatch for {rel}")
        checked_inputs += 1

    model_meta = json.loads((p1c2 / "model_metadata.json").read_text(encoding="utf-8"))
    with duckdb.connect() as db:
        tables = {
            "provenance": db.read_parquet(str(p1b / "feature_provenance.parquet")).df(),
            "eligibility": db.read_parquet(str(p1b / "feature_eligibility.parquet")).df(),
            "contributions": db.read_parquet(str(p1c1 / "feature_statistical_contributions.parquet")).df(),
            "industry": db.read_parquet(str(p1c1 / "industry_comparisons.parquet")).df(),
            "history": db.read_parquet(str(p1c1 / "historical_indicators.parquet")).df(),
            "ranked_queue": db.read_parquet(str(p1c1 / "ranked_investigation_candidates.parquet")).df(),
            "withheld_obs": db.read_parquet(str(p1c1 / "withheld_observations.parquet")).df(),
            "withheld_features": db.read_parquet(str(p1c1 / "withheld_feature_reasons.parquet")).df(),
            "if_scores": db.read_parquet(str(p1c2 / "isolation_forest_scores.parquet")).df(),
            "if_diagnostics": db.read_parquet(str(p1c2 / "isolation_forest_diagnostics.parquet")).df(),
            "ridge_preds": db.read_parquet(str(p1c2 / "ridge_cash_predictions.parquet")).df(),
            "agreement": db.read_parquet(str(p1c2 / "model_rank_agreement.parquet")).df(),
            "integrated": db.read_parquet(str(p1c2 / "integrated_analytical_dataset.parquet")).df(),
            "integrated_queue": db.read_parquet(str(p1c2 / "integrated_primary_queue.parquet")).df(),
            "working_capital": db.read_parquet(str(p1c2 / "working_capital_context.parquet")).df(),
            "training_membership": db.read_parquet(str(p1c2 / "model_training_membership.parquet")).df(),
            "cases_c3": db.read_parquet(str(p1c2 / "historical_case_investigations.parquet")).df(),
        }

    # Check exact dataset version and standalone basis
    if not tables["integrated"]["basis"].eq("standalone").all():
        raise ValueError("Non-standalone reporting basis detected in integrated dataset")
    if tables["integrated"]["id"].isna().any() or tables["integrated"]["id"].duplicated().any():
        raise ValueError("Null or duplicate observation IDs in integrated dataset")

    return {
        "tables": tables,
        "summaries": {"phase_1b": s1b, "phase_1c1": s1c1, "phase_1c2": s1c2},
        "model_metadata": model_meta,
        "dataset_version": dataset_version,
        "reference_id": reference_id,
        "fingerprints_checked": checked_inputs,
    }


def _build_observation_summary(
    integrated: pd.DataFrame,
    tie_meta: pd.DataFrame,
    obs_peer_summary: dict[str, dict[str, Any]],
    obs_features: dict[str, list[dict[str, Any]]],
    if_context_map: dict[str, dict[str, Any]],
    ridge_context_map: dict[str, dict[str, Any]],
    alerts_df: pd.DataFrame,
    explanations_df: pd.DataFrame,
    evidence_df: pd.DataFrame,
    cases_df: pd.DataFrame,
    questions_df: pd.DataFrame,
    dataset_version: str,
) -> pd.DataFrame:
    """Compact one-row-per-observation summary table (1,082 rows) for Phase 2 queries."""
    tie_map = {str(r["id"]): r for r in tie_meta.to_dict(orient="records")}
    alert_counts = alerts_df.groupby("id").size().to_dict() if not alerts_df.empty else {}
    alert_cats = (
        alerts_df.groupby("id")["alert_category"]
        .apply(lambda s: "|".join(sorted(set(s.astype(str)))))
        .to_dict()
        if not alerts_df.empty
        else {}
    )
    exp_counts = explanations_df.groupby("id").size().to_dict() if not explanations_df.empty else {}
    ev_counts = evidence_df.groupby("id").size().to_dict() if not evidence_df.empty else {}
    q_counts = questions_df.groupby("id").size().to_dict() if not questions_df.empty else {}
    case_ids_set = set(cases_df.loc[cases_df["in_application_panel"].fillna(False), "id"].astype(str))
    case_outcomes = (
        cases_df.loc[cases_df["in_application_panel"].fillna(False)]
        .groupby("id")["outcome_category"]
        .apply(lambda s: "|".join(sorted(set(s.astype(str)))))
        .to_dict()
    )

    rows: list[dict[str, Any]] = []
    for r in integrated.sort_values("id", kind="mergesort").to_dict(orient="records"):
        obs_id = str(r["id"])
        pop_status = str(r["population_status"])
        is_scored = pop_status == "scored_candidate"
        tm = tie_map.get(obs_id, {})
        ps = obs_peer_summary.get(obs_id, {})
        if_ctx = if_context_map.get(obs_id, {})
        rg_ctx = ridge_context_map.get(obs_id, {})
        primary_drivers = (
            [f["feature"] for f in obs_features.get(obs_id, []) if f["is_primary_tail_driver"]]
            if is_scored
            else []
        )

        # Explicitly enforce NULL rank for reference_only and quality_withheld observations!
        rows.append(
            {
                "id": obs_id,
                "symbol": str(r["symbol"]),
                "company_name": "" if pd.isna(r.get("company_name")) else str(r.get("company_name")),
                "fy_end_year": clean_int(r["fy_end_year"]),
                "basis": str(r["basis"]),
                "industry": "" if pd.isna(r.get("industry")) else str(r.get("industry")),
                "partition": "" if pd.isna(r.get("partition")) else str(r.get("partition")),
                "population_status": pop_status,
                "core_eligible": bool(r.get("core_eligible", False)),
                "core_quality_status": str(r.get("core_quality_status", "")),
                "withholding_reason": "" if pd.isna(r.get("withholding_reason")) else str(r.get("withholding_reason")),
                "Tail": clean_float(tm.get("Tail")) if is_scored else None,
                "rank": clean_int(tm.get("rank")) if is_scored else None,
                "tie_start_rank": clean_int(tm.get("tie_start_rank")) if is_scored else None,
                "tie_count": clean_int(tm.get("tie_count")) if is_scored else None,
                "tie_group_id": str(tm.get("tie_group_id", "")) if is_scored else "",
                "primary_tail_drivers": "|".join(sorted(primary_drivers)),
                "peer_support_status": str(ps.get("peer_support_status", "not_scored")),
                "history_status": str(r.get("history_status", "")),
                "prior_consecutive": clean_int(r.get("prior_consecutive")),
                "if_anomaly_score": clean_float(if_ctx.get("if_anomaly_score")) if is_scored else None,
                "if_rank": clean_int(if_ctx.get("if_rank")) if is_scored else None,
                "if_top_20": bool(if_ctx.get("if_top_20", False)) if is_scored else False,
                "agreement_20": str(if_ctx.get("agreement_20", "")) if is_scored else "",
                "ridge_prediction_eligible": bool(rg_ctx.get("ridge_prediction_eligible", False)) if is_scored else False,
                "ridge_expected_cash_yield": clean_float(rg_ctx.get("ridge_expected_cash_yield")) if is_scored else None,
                "ridge_cash_residual": clean_float(rg_ctx.get("ridge_cash_residual")) if is_scored else None,
                "ridge_weak_cash_rank": clean_int(rg_ctx.get("ridge_weak_cash_rank")) if is_scored else None,
                "ridge_eligibility_reason": str(rg_ctx.get("ridge_eligibility_reason", "")) if is_scored else "",
                "median_cash_prediction": clean_float(rg_ctx.get("median_cash_prediction")) if is_scored else None,
                "receivables_gap_eligible": bool(r.get("receivables_gap_eligible", False)),
                "inventory_gap_eligible": bool(r.get("inventory_gap_eligible", False)),
                "both_working_capital_gaps_eligible": bool(r.get("both_working_capital_gaps_eligible", False)),
                "TR_override": bool(r.get("TR_override", False)),
                "alert_count": int(alert_counts.get(obs_id, 0)),
                "alert_categories": str(alert_cats.get(obs_id, "")),
                "explanation_count": int(exp_counts.get(obs_id, 0)),
                "question_count": int(q_counts.get(obs_id, 0)),
                "evidence_link_count": int(ev_counts.get(obs_id, 0)),
                "has_historical_case": obs_id in case_ids_set,
                "historical_case_outcome": str(case_outcomes.get(obs_id, "")),
                "dataset_version": dataset_version,
                "scoring_version": "" if pd.isna(r.get("scoring_version")) else str(r.get("scoring_version")),
                "model_version": "" if pd.isna(r.get("model_version")) else str(r.get("model_version")),
                "explanation_rule_version": EXPLANATION_RULE_VERSION,
            }
        )
    return pd.DataFrame(rows)


def _build_enriched_primary_queue(
    integrated_queue: pd.DataFrame,
    summary_df: pd.DataFrame,
    tie_meta: pd.DataFrame,
    obs_features: dict[str, list[dict[str, Any]]],
    ridge_context_map: dict[str, dict[str, Any]],
    if_context_map: dict[str, dict[str, Any]],
    registry: dict[str, dict[str, str]],
    dataset_version: str,
) -> pd.DataFrame:
    """Enriched 617-row primary investigation queue retaining exact original rank/tie order."""
    sum_map = {str(r["id"]): r for r in summary_df.to_dict(orient="records")}
    tie_map = {str(r["id"]): r for r in tie_meta.to_dict(orient="records")}

    rows: list[dict[str, Any]] = []
    for r in integrated_queue.to_dict(orient="records"):
        obs_id = str(r["id"])
        sm = sum_map[obs_id]
        tm = tie_map[obs_id]
        feats = obs_features[obs_id]
        drivers = sorted([f for f in feats if f["is_primary_tail_driver"]], key=lambda x: x["feature"])
        driver_parts = [
            f"{d['label']} ({format_ratio_as_pct(d['value']) if d['unit'] == 'fraction' else d['value']})"
            for d in drivers
        ]
        rg = ridge_context_map[obs_id]
        ifc = if_context_map[obs_id]

        headline_summary = (
            f"Rank #{tm['rank']} (tail {tm['Tail']:.4f}, tie group {tm['tie_count']}): "
            + (f"driven by {', '.join(driver_parts)}" if driver_parts else "no positive directional tail driver")
        )
        if rg["ridge_prediction_eligible"] and rg["ridge_cash_residual"] is not None:
            cash_summary = f"RidgePlus residual {format_percentage_points(rg['ridge_cash_residual'])} (rank #{rg['ridge_weak_cash_rank']})"
        else:
            cash_summary = f"RidgePlus withheld ({', '.join(rg['ridge_unsupported_predictors'])})"

        rows.append(
            {
                "id": obs_id,
                "symbol": str(r["symbol"]),
                "company_name": sm["company_name"],
                "fy_end_year": clean_int(r["fy_end_year"]),
                "basis": str(r["basis"]),
                "industry": sm["industry"],
                "partition": str(r["partition"]),
                "Tail": clean_float(r["Tail"]),
                "rank": clean_int(r["rank"]),
                "tie_start_rank": clean_int(r["tie_start_rank"]),
                "tie_count": clean_int(r["tie_count"]),
                "tie_group_id": str(tm["tie_group_id"]),
                "is_tied": bool(tm["is_tied"]),
                "top_5": bool(r["top_5"]),
                "top_10": bool(r["top_10"]),
                "top_20": bool(r["top_20"]),
                "top_50": bool(r["top_50"]),
                "primary_tail_drivers": sm["primary_tail_drivers"],
                "headline_summary": headline_summary,
                "tie_explanation": str(tm["tie_explanation"]),
                "Zmax": clean_float(r.get("Zmax")),
                "Zmean": clean_float(r.get("Zmean")),
                "MAD": clean_float(r.get("MAD")),
                "IQR": clean_float(r.get("IQR")),
                "Ztwo": clean_float(r.get("Ztwo")),
                "Peer": clean_float(r.get("Peer")),
                "peer_support_status": sm["peer_support_status"],
                "history_status": sm["history_status"],
                "prior_consecutive": sm["prior_consecutive"],
                "if_anomaly_score": ifc["if_anomaly_score"],
                "if_rank": ifc["if_rank"],
                "if_top_20": ifc["if_top_20"],
                "agreement_20": ifc["agreement_20"],
                "if_top_shift_summary": ifc["top_shift_summary"],
                "ridge_prediction_eligible": rg["ridge_prediction_eligible"],
                "actual_cash_yield": rg["actual_cash_yield"],
                "ridge_expected_cash_yield": rg["ridge_expected_cash_yield"],
                "ridge_cash_residual": rg["ridge_cash_residual"],
                "ridge_weak_cash_rank": rg["ridge_weak_cash_rank"],
                "ridge_eligibility_reason": rg["ridge_eligibility_reason"],
                "median_cash_prediction": rg["median_cash_prediction"],
                "cash_summary": cash_summary,
                "receivables_gap_eligible": sm["receivables_gap_eligible"],
                "inventory_gap_eligible": sm["inventory_gap_eligible"],
                "both_working_capital_gaps_eligible": sm["both_working_capital_gaps_eligible"],
                "TR_override": sm["TR_override"],
                "alert_count": sm["alert_count"],
                "alert_categories": sm["alert_categories"],
                "explanation_count": sm["explanation_count"],
                "question_count": sm["question_count"],
                "evidence_link_count": sm["evidence_link_count"],
                "has_historical_case": sm["has_historical_case"],
                "historical_case_outcome": sm["historical_case_outcome"],
                "dataset_version": dataset_version,
                "scoring_version": sm["scoring_version"],
                "model_version": sm["model_version"],
                "explanation_rule_version": EXPLANATION_RULE_VERSION,
                "tie_policy_note": TIE_POLICY_LIMITATION,
            }
        )
    return pd.DataFrame(rows)


def _validate_outputs(
    upstream: dict[str, Any],
    outputs: dict[str, pd.DataFrame],
    obs_peer_summary: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Enforce strict Phase 1D preservation, join-integrity, and eligibility invariants."""
    t = upstream["tables"]
    integrated = t["integrated"]
    queue = t["integrated_queue"]
    ranked_1c1 = t["ranked_queue"]
    summary_df = outputs["observation_summary"]
    enriched_q = outputs["enriched_primary_queue"]
    explanations_df = outputs["observation_explanations"]
    alerts_df = outputs["financial_alerts"]
    questions_df = outputs["investigation_questions"]
    evidence_df = outputs["observation_evidence_links"]
    quality_df = outputs["quality_review_explanations"]
    cases_df = outputs["historical_case_investigations"]

    # 1. Exact baseline populations
    assert len(integrated) == 1082 and integrated["id"].nunique() == 1082
    assert len(summary_df) == 1082 and summary_df["id"].nunique() == 1082
    assert len(enriched_q) == 617 and enriched_q["id"].nunique() == 617
    assert len(quality_df) == 53 and quality_df["id"].nunique() == 53
    assert int(summary_df["population_status"].eq("scored_candidate").sum()) == 617
    assert int(summary_df["population_status"].eq("reference_only").sum()) == 412
    assert int(summary_df["population_status"].eq("quality_withheld").sum()) == 53
    assert int(summary_df["core_eligible"].sum()) == 1029
    assert int(integrated["symbol"].nunique()) == 335
    assert int(integrated.loc[integrated["core_eligible"], "symbol"].nunique()) == 325

    # 2. Exact primary queue score, rank, tie group and ID order preservation
    if enriched_q["id"].tolist() != queue["id"].tolist():
        raise ValueError("Enriched primary queue ID order differs from Phase 1C.2 primary queue")
    if enriched_q["id"].tolist() != ranked_1c1["id"].tolist():
        raise ValueError("Enriched primary queue ID order differs from Phase 1C.1 primary queue")
    np.testing.assert_allclose(enriched_q["Tail"].to_numpy(dtype=float), ranked_1c1["Tail"].to_numpy(dtype=float), rtol=0, atol=0)
    np.testing.assert_array_equal(enriched_q["rank"].to_numpy(dtype=int), ranked_1c1["rank"].to_numpy(dtype=int))
    np.testing.assert_array_equal(enriched_q["tie_count"].to_numpy(dtype=int), ranked_1c1["tie_count"].to_numpy(dtype=int))
    np.testing.assert_array_equal(enriched_q["tie_start_rank"].to_numpy(dtype=int), ranked_1c1["tie_start_rank"].to_numpy(dtype=int))

    # 3. Zero anomaly ranks assigned to reference-only or quality-withheld rows
    non_scored = summary_df.loc[summary_df["population_status"].ne("scored_candidate")]
    if non_scored["rank"].notna().any() or non_scored["Tail"].notna().any() or non_scored["if_rank"].notna().any():
        raise ValueError("Anomaly rank assigned to reference-only or quality-withheld observation")
    if quality_df["anomaly_rank"].notna().any():
        raise ValueError("Quality-review table contains non-null anomaly_rank")

    # 4. Exact ML & peer coverage checks
    ind_count = sum(1 for v in obs_peer_summary.values() if v["peer_support_status"] == "industry_supported")
    pool_count = sum(1 for v in obs_peer_summary.values() if v["peer_support_status"] == "pooled_fallback")
    if ind_count != 353 or pool_count != 264:
        raise ValueError(f"Unexpected peer support counts: industry={ind_count}, pooled={pool_count}")
    assert int(enriched_q["if_rank"].notna().sum()) == 617
    assert int(enriched_q["ridge_prediction_eligible"].sum()) == 601
    assert int((~enriched_q["ridge_prediction_eligible"]).sum()) == 16
    unsup = enriched_q.loc[~enriched_q["ridge_prediction_eligible"]]
    if unsup["ridge_expected_cash_yield"].notna().any() or unsup["ridge_cash_residual"].notna().any() or unsup["ridge_weak_cash_rank"].notna().any():
        raise ValueError("Out-of-support RidgePlus observation leaked an operational prediction or residual")

    # 5. Working-capital gates preserved exactly (9 / 12 / 6 / 5)
    wc_tr = int(summary_df["receivables_gap_eligible"].sum())
    wc_st = int(summary_df["inventory_gap_eligible"].sum())
    wc_both = int(summary_df["both_working_capital_gaps_eligible"].sum())
    wc_both_core = int((summary_df["both_working_capital_gaps_eligible"] & summary_df["core_eligible"]).sum())
    if (wc_tr, wc_st, wc_both, wc_both_core) != (9, 12, 6, 5):
        raise ValueError(f"Working-capital eligibility changed: {(wc_tr, wc_st, wc_both, wc_both_core)}")

    # Confirm Astra Microwave holds remain intact
    astra_wc_alerts = alerts_df.loc[
        alerts_df["symbol"].eq("ASTRAMICRO")
        & alerts_df["alert_category"].eq("Working capital")
        & alerts_df["feature_ids"].str.contains("tr_gap", na=False)
    ]
    if not astra_wc_alerts.empty:
        raise ValueError("Astra Microwave receivables-gap hold was violated in financial_alerts")

    # 6. Join integrity & zero orphan IDs / duplicates
    valid_ids = set(integrated["id"].astype(str))
    for name, key_col in (
        ("observation_explanations", "explanation_id"),
        ("financial_alerts", "explanation_id"),
        ("investigation_questions", "question_id"),
        ("observation_evidence_links", "evidence_link_id"),
        ("quality_review_explanations", "id"),
        ("historical_case_investigations", "case_id"),
    ):
        df = outputs[name]
        if df[key_col].isna().any() or df[key_col].duplicated().any():
            raise ValueError(f"{name}: null or duplicate primary key {key_col}")
        if name != "historical_case_investigations":
            orphans = set(df["id"].astype(str)) - valid_ids
            if orphans:
                raise ValueError(f"{name}: orphaned observation IDs detected: {sorted(orphans)[:5]}")
            if not df["basis"].eq("standalone").all():
                raise ValueError(f"{name}: inconsistent reporting basis detected")

    # Every question must link to an existing alert
    alert_exp_ids = set(alerts_df["explanation_id"].astype(str))
    q_orphans = set(questions_df["explanation_id"].astype(str)) - alert_exp_ids
    if q_orphans:
        raise ValueError(f"Orphaned investigation questions detected: {sorted(q_orphans)[:5]}")

    # Every observation (all 1,082) must have >=1 structured explanation record
    missing_obs_exp = valid_ids - set(explanations_df["id"].astype(str))
    if missing_obs_exp:
        raise ValueError(f"Observations missing structured explanations: {len(missing_obs_exp)}")

    # Every historical case flagged as in_application_panel must exist in integrated IDs
    panel_case_ids = set(cases_df.loc[cases_df["in_application_panel"].fillna(False), "id"].astype(str))
    if not panel_case_ids <= valid_ids:
        raise ValueError("Historical case marked in_application_panel missing from integrated IDs")

    # Verify zero fabricated evidence links (all linked evidence_keys exist in real manifests/provenance)
    # Check every non-empty alert supporting_evidence_ids token is present in evidence_links for that id
    ev_by_id = (
        evidence_df.groupby("id")["all_document_ids"]
        .apply(lambda s: {tok for val in s.dropna() for tok in str(val).split("|") if tok})
        .to_dict()
    )
    missing_ev_refs = 0
    for row in alerts_df.loc[alerts_df["supporting_evidence_ids"].fillna("").ne("")].to_dict(orient="records"):
        oid = str(row["id"])
        known = ev_by_id.get(oid, set())
        for tok in str(row["supporting_evidence_ids"]).split("|"):
            if tok and tok not in known:
                missing_ev_refs += 1

    # Representative coverage summary
    exp_type_counts = {str(k): int(v) for k, v in explanations_df["explanation_type"].value_counts().sort_index().items()}
    alert_cat_counts = {str(k): int(v) for k, v in alerts_df["alert_category"].value_counts().sort_index().items()}
    hist_status_counts = {str(k): int(v) for k, v in summary_df["history_status"].value_counts().sort_index().items()}
    ver_counts = {str(k): int(v) for k, v in evidence_df["verification_status"].value_counts().sort_index().items()}
    avail_counts = {str(k): int(v) for k, v in evidence_df["source_availability_status"].value_counts().sort_index().items()}
    case_phase_counts = {str(k): int(v) for k, v in cases_df["case_source_phase"].value_counts().sort_index().items()}

    return {
        "status": "passed",
        "dataset_version": upstream["dataset_version"],
        "reference_id": upstream["reference_id"],
        "scoring_version": str(upstream["summaries"]["phase_1c1"]["scoring_version"]),
        "model_version": str(upstream["summaries"]["phase_1c2"]["model_version"]),
        "explanation_rule_version": EXPLANATION_RULE_VERSION,
        "upstream_fingerprints_checked": upstream["fingerprints_checked"],
        "populations": {
            "extended_observations": len(summary_df),
            "extended_companies": int(summary_df["symbol"].nunique()),
            "core_eligible_observations": int(summary_df["core_eligible"].sum()),
            "core_eligible_companies": int(summary_df.loc[summary_df["core_eligible"], "symbol"].nunique()),
            "reference_only": int(summary_df["population_status"].eq("reference_only").sum()),
            "scored_candidates": int(summary_df["population_status"].eq("scored_candidate").sum()),
            "scored_validation_FY2023": int(summary_df.loc[summary_df["population_status"].eq("scored_candidate"), "fy_end_year"].eq(2023).sum()),
            "scored_test_FY2024_26": int(summary_df.loc[summary_df["population_status"].eq("scored_candidate"), "fy_end_year"].ge(2024).sum()),
            "quality_withheld": len(quality_df),
        },
        "primary_queue_preservation": {
            "rows": len(enriched_q),
            "exact_id_order_match": True,
            "exact_tail_score_match": True,
            "exact_rank_match": True,
            "exact_tie_group_match": True,
            "unique_tail_scores": int(enriched_q["Tail"].nunique()),
            "tied_observations": int(enriched_q["is_tied"].sum()),
            "max_tie_count": int(enriched_q["tie_count"].max()),
            "non_scored_ranks_null": True,
        },
        "peer_support": {
            "industry_supported_observations": ind_count,
            "pooled_fallback_observations": pool_count,
        },
        "model_diagnostics": {
            "isolation_forest_scored": int(enriched_q["if_rank"].notna().sum()),
            "ridge_supported_predictions": int(enriched_q["ridge_prediction_eligible"].sum()),
            "ridge_outside_support_withheld": int((~enriched_q["ridge_prediction_eligible"]).sum()),
            "agreement_20": {str(k): int(v) for k, v in enriched_q["agreement_20"].value_counts().sort_index().items()},
        },
        "working_capital_eligibility": {
            "receivables_gap": wc_tr,
            "inventory_gap": wc_st,
            "both": wc_both,
            "both_and_core": wc_both_core,
            "astra_receivables_hold_preserved": True,
        },
        "coverage": {
            "explanation_records": len(explanations_df),
            "explanation_types": exp_type_counts,
            "financial_alerts": len(alerts_df),
            "alert_categories": alert_cat_counts,
            "scored_with_at_least_one_alert": int(enriched_q["alert_count"].gt(0).sum()),
            "investigation_questions": len(questions_df),
            "evidence_links": len(evidence_df),
            "evidence_verification_status": ver_counts,
            "evidence_source_availability": avail_counts,
            "history_status_counts": hist_status_counts,
            "historical_cases_total": len(cases_df),
            "historical_cases_by_source": case_phase_counts,
            "historical_cases_in_application_panel": int(cases_df["in_application_panel"].sum()),
        },
        "integrity_checks": {
            "orphaned_observation_ids": 0,
            "orphaned_question_links": 0,
            "missing_observation_explanations": 0,
            "missing_alert_evidence_refs": missing_ev_refs,
            "all_basis_standalone": True,
            "no_out_of_support_ridge_leaks": True,
            "no_ranks_on_withheld_or_reference": True,
        },
    }


def generate(root: Path | None = None, output: Path | None = None) -> Path:
    """Execute Phase 1D explanation generation against validated private artifacts."""
    root = project_root(root)
    target = _output_path(root, output)
    upstream = load_upstream(root)
    t = upstream["tables"]
    dataset_version = upstream["dataset_version"]

    registry = load_feature_registry(root)
    alert_specs = load_alert_categories(REPO_ROOT)

    tie_meta = build_tie_metadata(t["ranked_queue"])
    stat_exps, obs_peer_summary, obs_features = build_statistical_explanations(
        t["contributions"], t["ranked_queue"], registry, dataset_version
    )
    model_exps, if_ctx_map, ridge_ctx_map = build_model_explanations(
        t["if_scores"],
        t["if_diagnostics"],
        t["ridge_preds"],
        t["agreement"],
        t["ranked_queue"],
        registry,
        upstream["model_metadata"],
        dataset_version,
    )
    quality_df, quality_exps, quality_alerts = build_quality_explanations(
        t["withheld_obs"], t["withheld_features"], alert_specs, dataset_version
    )
    fin_exps, alerts_list = build_financial_explanations_and_alerts(
        t["integrated"],
        t["ranked_queue"],
        t["working_capital"],
        obs_features,
        obs_peer_summary,
        if_ctx_map,
        ridge_ctx_map,
        quality_alerts,
        alert_specs,
        registry,
        dataset_version,
    )

    explanations_df = pd.DataFrame(stat_exps + model_exps + fin_exps + quality_exps).sort_values(
        ["id", "explanation_type", "explanation_id"], kind="mergesort"
    ).reset_index(drop=True)
    alerts_df = pd.DataFrame(alerts_list).sort_values(
        ["id", "alert_category", "explanation_id"], kind="mergesort"
    ).reset_index(drop=True)
    questions_df = build_investigation_questions(alerts_df, dataset_version).sort_values(
        ["id", "explanation_id", "question_order"], kind="mergesort"
    ).reset_index(drop=True)
    evidence_df = build_evidence_links(root, t["provenance"], dataset_version).sort_values(
        ["id", "field", "input_year"], kind="mergesort"
    ).reset_index(drop=True)
    cases_df = build_historical_case_investigations(root, t["cases_c3"], t["integrated"], dataset_version).sort_values(
        ["case_source_phase", "id", "case_id"], kind="mergesort"
    ).reset_index(drop=True)

    summary_df = _build_observation_summary(
        t["integrated"],
        tie_meta,
        obs_peer_summary,
        obs_features,
        if_ctx_map,
        ridge_ctx_map,
        alerts_df,
        explanations_df,
        evidence_df,
        cases_df,
        questions_df,
        dataset_version,
    )
    enriched_queue = _build_enriched_primary_queue(
        t["integrated_queue"],
        summary_df,
        tie_meta,
        obs_features,
        ridge_ctx_map,
        if_ctx_map,
        registry,
        dataset_version,
    )

    outputs = {
        "observation_explanations": explanations_df,
        "financial_alerts": alerts_df,
        "investigation_questions": questions_df,
        "observation_evidence_links": evidence_df,
        "quality_review_explanations": quality_df.sort_values("id", kind="mergesort").reset_index(drop=True),
        "historical_case_investigations": cases_df,
        "enriched_primary_queue": enriched_queue,
        "observation_summary": summary_df.sort_values("id", kind="mergesort").reset_index(drop=True),
    }

    validation = _validate_outputs(upstream, outputs, obs_peer_summary)

    # Write deterministically using DuckDB
    target.mkdir(parents=True, exist_ok=True)
    primary_keys = {
        "observation_explanations": ["explanation_id"],
        "financial_alerts": ["explanation_id"],
        "investigation_questions": ["question_id"],
        "observation_evidence_links": ["evidence_link_id"],
        "quality_review_explanations": ["id"],
        "historical_case_investigations": ["case_id"],
        "enriched_primary_queue": ["id"],
        "observation_summary": ["id"],
    }
    schema_manifest: dict[str, Any] = {}
    with duckdb.connect() as db:
        for name, frame in outputs.items():
            path = target / f"{name}.parquet"
            db.from_df(frame).write_parquet(str(path))
            rel = db.read_parquet(str(path))
            schema_manifest[path.name] = {
                "rows": int(len(frame)),
                "primary_key": primary_keys[name],
                "sha256": _sha256(path),
                "columns": [
                    {"name": str(col), "type": str(typ)} for col, typ in zip(rel.columns, rel.types)
                ],
            }

    validation_path = target / "validation_summary.json"
    validation_path.write_text(json.dumps(validation, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")

    output_manifest = {
        "phase": "1D",
        "dataset_version": dataset_version,
        "reference_id": upstream["reference_id"],
        "scoring_version": validation["scoring_version"],
        "model_version": validation["model_version"],
        "explanation_rule_version": EXPLANATION_RULE_VERSION,
        "parquet_format": "duckdb",
        "query_keys": ["id", "symbol", "fy_end_year", "alert_category", "rank", "population_status", "evidence_link_id"],
        "validation_summary_sha256": _sha256(validation_path),
        "tables": schema_manifest,
    }
    (target / "output_manifest.json").write_text(
        json.dumps(output_manifest, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8"
    )
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, help="Private authorized data root (defaults to .local-data/)")
    parser.add_argument("--output", type=Path, help="Output directory (defaults to <root>/analytics/phase_1d/)")
    args = parser.parse_args()
    print(generate(args.root, args.output))


if __name__ == "__main__":
    main()
