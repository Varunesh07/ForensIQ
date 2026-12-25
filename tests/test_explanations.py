"""Focused tests for Phase 1D financial explainability and unified pipeline orchestration."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import duckdb
import numpy as np
import pandas as pd

from analytics.config import project_root
from analytics.explanations.evidence import build_evidence_links
from analytics.explanations.financial import build_financial_explanations_and_alerts
from analytics.explanations.investigation import build_investigation_questions
from analytics.explanations.model_context import build_model_explanations
from analytics.explanations.pipeline import generate as generate_1d
from analytics.explanations.quality import build_quality_explanations
from analytics.explanations.rules import (
    ALERT_CATEGORY_SPECS,
    EXPLANATION_RULE_VERSION,
    clean_float,
    format_crore,
    format_percentage_points,
    format_ratio_as_pct,
    load_feature_registry,
)
from analytics.explanations.statistical import build_statistical_explanations, build_tie_metadata
from analytics.pipeline import _parse_stages, run_pipeline, validate_existing


def _mini_registry() -> dict[str, dict[str, str]]:
    return {
        "sales_growth": {"feature": "sales_growth", "label": "Operating revenue growth", "units": "fraction", "formula": "S/S0 - 1"},
        "net_margin": {"feature": "net_margin", "label": "Net profit margin", "units": "fraction", "formula": "P/S"},
        "asset_growth": {"feature": "asset_growth", "label": "Asset growth", "units": "fraction", "formula": "A/A0 - 1"},
        "ocf_assets": {"feature": "ocf_assets", "label": "Operating cash flow yield", "units": "fraction", "formula": "C/A"},
        "accruals": {"feature": "accruals", "label": "Accruals ratio", "units": "fraction", "formula": "(P-C)/avg(A)"},
        "tr_gap": {"feature": "tr_gap", "label": "Receivables growth gap", "units": "fraction", "formula": "R/R0 - S/S0"},
        "stock_gap": {"feature": "stock_gap", "label": "Inventory growth gap", "units": "fraction", "formula": "I/I0 - S/S0"},
        "asset_turnover": {"feature": "asset_turnover", "label": "Asset turnover", "units": "multiple", "formula": "S/avg(A)"},
        "current_ratio": {"feature": "current_ratio", "label": "Current ratio", "units": "multiple", "formula": "CA/CL"},
    }


class FormattingAndRulesTests(unittest.TestCase):
    def test_ratio_percentage_points_and_missing_formatting(self):
        self.assertEqual(format_ratio_as_pct(0.1234), "12.3%")
        self.assertEqual(format_ratio_as_pct(-0.2084), "-20.8%")
        self.assertEqual(format_ratio_as_pct(None), "unavailable")
        self.assertEqual(format_ratio_as_pct(float("nan")), "unavailable")
        self.assertEqual(format_percentage_points(-0.147), "-14.7 pp")
        self.assertEqual(format_percentage_points(0.052), "+5.2 pp")
        self.assertEqual(format_percentage_points(float("inf")), "unavailable")
        self.assertEqual(format_crore(1234.5), "INR 1,234.50 crore")
        self.assertEqual(format_crore(None), "unavailable")
        self.assertIsNone(clean_float(float("nan")))
        self.assertIsNone(clean_float(None))
        self.assertEqual(clean_float(0.0), 0.0)


class SyntheticExplanationTests(unittest.TestCase):
    def _synthetic_inputs(self):
        registry = _mini_registry()
        ranked = pd.DataFrame(
            [
                {"id": "AAA_2025", "symbol": "AAA", "fy_end_year": 2025, "basis": "standalone", "Tail": 0.9, "rank": 1, "tie_start_rank": 1, "tie_count": 2, "partition": "historical_test", "scoring_version": "s1"},
                {"id": "BBB_2025", "symbol": "BBB", "fy_end_year": 2025, "basis": "standalone", "Tail": 0.9, "rank": 2, "tie_start_rank": 1, "tie_count": 2, "partition": "historical_test", "scoring_version": "s1"},
            ]
        )
        rows = []
        for oid, peer_ref, fb, ind_n, ind_c, val_sg, val_ocf in (
            ("AAA_2025", "industry:IT", "", 30, 12, 0.8, -0.05),
            ("BBB_2025", "pooled", "insufficient_industry_support", 10, 4, -0.1, 0.12),
        ):
            for feat, val, d, td in (
                ("sales_growth", val_sg, 1, 0.9 if oid == "AAA_2025" else 0.0),
                ("net_margin", -0.15 if oid == "AAA_2025" else 0.10, 1, 0.0),
                ("asset_growth", 0.25 if oid == "AAA_2025" else 0.05, 1, 0.3),
                ("ocf_assets", val_ocf, -1, 0.5 if oid == "AAA_2025" else 0.0),
                ("accruals", 0.12 if oid == "AAA_2025" else -0.02, 1, 0.9 if oid == "BBB_2025" else 0.4),
            ):
                rows.append(
                    {
                        "id": oid, "feature": feat, "value": val, "reference_id": "ref1",
                        "direction": d, "reference_n": 100, "reference_mean": 0.05, "z_scale": 0.1,
                        "median": 0.06, "q10": -0.05, "q25": 0.01, "q75": 0.12, "q90": 0.20,
                        "z": 1.5, "z_directional": 1.5 if td > 0 else 0.0, "z_opposite": 0.0,
                        "mad_z": 1.2, "iqr_deviation": 0.8, "empirical_signed": td if d == 1 else -td,
                        "tail_directional": td, "tie_count": 1, "out_of_range": False,
                        "peer_reference": peer_ref, "peer_fallback_reason": fb,
                        "industry_rows": ind_n, "industry_companies": ind_c,
                        "peer_reference_n": 30 if not fb else 100,
                        "peer_reference_companies": 12 if not fb else 50,
                        "peer_reference_first_year": 2018, "peer_reference_last_year": 2022,
                        "peer_median": 0.07, "peer_q25": 0.02, "peer_q75": 0.13,
                        "peer_mid_percentile": 0.8, "peer_deviation": 1.1,
                        "reference_first_year": 2018, "reference_last_year": 2022,
                        "sd_degenerate": False, "mad_fallback": False, "mad_degenerate": False,
                        "iqr_degenerate": False, "quality_status": "provisional_eligible",
                        "evidence_key": "", "latest_evidence_key": "", "c3_evidence_keys": "",
                        "correction_id": "", "latest_correction_id": "",
                    }
                )
        contributions = pd.DataFrame(rows)
        return registry, ranked, contributions

    def test_statistical_industry_pooled_and_ties(self):
        registry, ranked, contributions = self._synthetic_inputs()
        ties = build_tie_metadata(ranked)
        self.assertEqual(ties["tie_group_id"].nunique(), 1)
        self.assertTrue(ties["is_tied"].all())
        self.assertIn("shares primary empirical tail score", ties.iloc[0]["tie_explanation"])
        self.assertIn("deterministic only", ties.iloc[0]["tie_explanation"])

        recs, peer_sum, obs_feats = build_statistical_explanations(contributions, ranked, registry, "dv1")
        self.assertEqual(len(recs), 20)  # 2 obs x 5 features x (stat + peer)
        self.assertEqual(peer_sum["AAA_2025"]["peer_support_status"], "industry_supported")
        self.assertEqual(peer_sum["BBB_2025"]["peer_support_status"], "pooled_fallback")
        pooled_rec = next(r for r in recs if r["id"] == "BBB_2025" and r["explanation_type"] == "industry_context")
        self.assertEqual(pooled_rec["reference_population_type"], "pooled_fallback")
        self.assertIn("must not be interpreted as an industry comparison", pooled_rec["limitations"])
        self.assertIn("not fraud probability", next(r for r in recs if r["explanation_type"] == "statistical_feature")["limitations"])

    def test_if_and_ridge_supported_and_unsupported_withholding(self):
        registry, ranked, _ = self._synthetic_inputs()
        if_scores = pd.DataFrame(
            [
                {"id": "AAA_2025", "symbol": "AAA", "basis": "standalone", "fy_end_year": 2025, "if_raw_score": -0.6, "if_anomaly_score": 0.6, "if_rank": 1, "if_tie_count": 1, "if_top_5": True, "if_top_10": True, "if_top_20": True, "if_top_50": True, "if_model_version": "m1", "if_feature_configuration": "core"},
                {"id": "BBB_2025", "symbol": "BBB", "basis": "standalone", "fy_end_year": 2025, "if_raw_score": -0.4, "if_anomaly_score": 0.4, "if_rank": 2, "if_tie_count": 1, "if_top_5": True, "if_top_10": True, "if_top_20": False, "if_top_50": True, "if_model_version": "m1", "if_feature_configuration": "core"},
            ]
        )
        if_diag = pd.DataFrame(
            [
                {"id": "AAA_2025", "feature": "sales_growth", "observed_value": 0.8, "training_raw_median": 0.08, "original_anomaly_score": 0.6, "replacement_anomaly_score": 0.5, "median_replacement_impact": 0.1, "model_version": "m1"},
                {"id": "BBB_2025", "feature": "sales_growth", "observed_value": -0.1, "training_raw_median": 0.08, "original_anomaly_score": 0.4, "replacement_anomaly_score": 0.41, "median_replacement_impact": -0.01, "model_version": "m1"},
            ]
        )
        ridge = pd.DataFrame(
            [
                {"id": "AAA_2025", "symbol": "AAA", "basis": "standalone", "fy_end_year": 2025, "actual_cash_yield": -0.05, "ridge_expected_cash_yield": 0.08, "ridge_cash_residual": -0.13, "ridge_weak_cash_score": 0.13, "ridge_weak_cash_rank": 1.0, "median_cash_prediction": 0.10, "median_cash_residual": -0.15, "median_weak_cash_score": 0.15, "ridge_within_training_support": True, "ridge_unsupported_predictors": "", "ridge_prediction_eligible": True, "ridge_eligibility_reason": "eligible", "ridge_model_version": "m1", "ridge_predictor_configuration": "sales_growth|asset_growth|net_margin|asset_turnover"},
                {"id": "BBB_2025", "symbol": "BBB", "basis": "standalone", "fy_end_year": 2025, "actual_cash_yield": 0.12, "ridge_expected_cash_yield": 9.99, "ridge_cash_residual": -9.87, "ridge_weak_cash_score": 9.87, "ridge_weak_cash_rank": 99.0, "median_cash_prediction": 0.10, "median_cash_residual": 0.02, "median_weak_cash_score": -0.02, "ridge_within_training_support": False, "ridge_unsupported_predictors": "asset_turnover", "ridge_prediction_eligible": False, "ridge_eligibility_reason": "outside_training_predictor_support", "ridge_model_version": "m1", "ridge_predictor_configuration": "sales_growth|asset_growth|net_margin|asset_turnover"},
            ]
        )
        agreement = pd.DataFrame(
            [
                {"id": "AAA_2025", "agreement_5": "both", "agreement_10": "both", "agreement_20": "both", "agreement_50": "both"},
                {"id": "BBB_2025", "agreement_5": "both", "agreement_10": "both", "agreement_20": "statistical_only", "agreement_50": "both"},
            ]
        )
        meta = [
            {"model_id": "IF_signed", "feature_order": ["sales_growth"], "training_observations": 412, "training_companies": 201, "training_first_fy": 2018, "training_last_fy": 2022, "random_seed": 19027},
            {"model_id": "RidgePlus_cash", "feature_order": ["sales_growth"], "training_observations": 412, "training_companies": 201, "training_first_fy": 2018, "training_last_fy": 2022, "hyperparameters": {"alpha": 5}},
        ]
        recs, if_ctx, rg_ctx = build_model_explanations(if_scores, if_diag, ridge, agreement, ranked, registry, meta, "dv1")
        # Non-causal IF disclaimer preserved
        if_rec = next(r for r in recs if r["id"] == "AAA_2025" and r["explanation_type"] == "isolation_forest")
        self.assertIn("not causal feature importance", if_rec["limitations"])
        # Out-of-support RidgePlus MUST suppress bogus 9.99 / -9.87 extrapolation
        self.assertIsNone(rg_ctx["BBB_2025"]["ridge_expected_cash_yield"])
        self.assertIsNone(rg_ctx["BBB_2025"]["ridge_cash_residual"])
        self.assertIsNone(rg_ctx["BBB_2025"]["ridge_weak_cash_rank"])
        self.assertEqual(rg_ctx["AAA_2025"]["ridge_cash_residual"], -0.13)
        self.assertIn("not a future cash flow forecast", next(r for r in recs if r["id"] == "AAA_2025" and r["explanation_type"] == "ridge_cash")["limitations"])

    def test_quality_withheld_has_no_rank_and_honest_wording(self):
        withheld_obs = pd.DataFrame(
            [
                {
                    "id": "ZZZ_2025", "symbol": "ZZZ", "fy_end_year": 2025, "basis": "standalone",
                    "withholding_reason": "core_quality_gate", "review_reasons": "later_input|scope_review",
                    "withheld_features": "accruals|net_margin", "missing_or_nonfinite_features": "",
                    "missing_source_fields": "cfo@2025", "restricted_source_fields": "",
                    "invalid_period_fields": "", "unverified_zero_fields": "",
                    "review_scope": True, "later": True, "phase0b_pat_change": False, "TR_override": False,
                    "correction_id": "", "latest_correction_id": "", "evidence_key": "",
                    "latest_evidence_key": "", "c3_evidence_keys": "", "evidence_url": "",
                    "core_quality_status": "withheld_core_review",
                }
            ]
        )
        withheld_feat = pd.DataFrame(
            [
                {"id": "ZZZ_2025", "feature": "net_margin", "eligible": False, "eligibility_state": "withheld", "review_reasons": "scope_review", "calculation_reason": "ok"}
            ]
        )
        q_df, q_exps, q_alerts = build_quality_explanations(withheld_obs, withheld_feat, ALERT_CATEGORY_SPECS, "dv1")
        self.assertEqual(len(q_df), 1)
        self.assertIsNone(q_df.iloc[0]["anomaly_rank"])
        self.assertEqual(q_df.iloc[0]["queue_type"], "quality_review")
        self.assertIn("does not confirm an extraction error", q_df.iloc[0]["financial_interpretation"])
        self.assertEqual(q_alerts[0]["alert_category"], "Data quality")
        qs = build_investigation_questions(pd.DataFrame(q_alerts), "dv1")
        self.assertGreater(len(qs), 0)
        self.assertFalse(qs["is_verified_finding"].any())

    def test_working_capital_gate_and_reference_only_no_rank(self):
        registry, ranked, contributions = self._synthetic_inputs()
        _, peer_sum, obs_feats = build_statistical_explanations(contributions, ranked, registry, "dv1")
        integrated = pd.DataFrame(
            [
                {"id": "AAA_2025", "symbol": "AAA", "fy_end_year": 2025, "basis": "standalone", "population_status": "scored_candidate", "history_status": "insufficient_history", "prior_consecutive": 0, "rolling_prior_count": 0, "scoring_version": "s1", "model_version": "m1", "ocf_assets": -0.05, "net_margin": -0.15, "accruals": 0.12, "asset_turnover": 1.0, "current_ratio": 1.2, "sales_growth": 0.8, "receivables_growth": 1.5, "inventory_growth": 0.9},
                {"id": "BBB_2025", "symbol": "BBB", "fy_end_year": 2025, "basis": "standalone", "population_status": "scored_candidate", "history_status": "adjacent_prior", "prior_consecutive": 1, "rolling_prior_count": 0, "previous_id": "BBB_2024", "prior_cash": -0.02, "repeated_negative_cash": False, "repeat_positive_accruals": False, "consecutive_margin_decline": True, "margin_drop": 0.05, "cash_drop": 0.0, "efficiency_drop": 0.0, "liquidity_drop": 0.2, "scoring_version": "s1", "model_version": "m1", "ocf_assets": 0.12, "net_margin": 0.10, "accruals": -0.02, "asset_turnover": 1.1, "current_ratio": 1.5, "sales_growth": -0.1, "receivables_growth": 0.2, "inventory_growth": 0.1},
                {"id": "REF_2021", "symbol": "REF", "fy_end_year": 2021, "basis": "standalone", "population_status": "reference_only", "model_reference_id": "ref1", "model_version": "m1", "sales_growth": 0.1, "net_margin": 0.1, "asset_growth": 0.1, "ocf_assets": 0.1, "accruals": 0.0},
            ]
        )
        # AAA_2025 has tr_gap INELIGIBLE -> must NOT produce tr_gap WC alert even if raw value present
        wc = pd.DataFrame(
            [{"id": "AAA_2025", "receivables_gap_eligible": False, "inventory_gap_eligible": True, "both_working_capital_gaps_eligible": False, "tr_gap": 0.7, "stock_gap": 0.1}]
        )
        if_ctx = {oid: {"if_anomaly_score": 0.5, "if_rank": 1, "if_top_20": False, "agreement_20": "neither", "if_model_version": "m1", "top_shift_features": [], "top_shift_summary": ""} for oid in ("AAA_2025", "BBB_2025")}
        rg_ctx = {oid: {"actual_cash_yield": 0.0, "ridge_expected_cash_yield": None, "ridge_cash_residual": None, "ridge_weak_cash_rank": None, "ridge_prediction_eligible": False, "median_cash_prediction": 0.1, "ridge_model_version": "m1"} for oid in ("AAA_2025", "BBB_2025")}
        exps, alerts = build_financial_explanations_and_alerts(
            integrated, ranked, wc, obs_feats, peer_sum, if_ctx, rg_ctx, [], ALERT_CATEGORY_SPECS, registry, "dv1"
        )
        wc_alerts = [a for a in alerts if a["alert_category"] == "Working capital"]
        self.assertEqual(len(wc_alerts), 1)
        self.assertIn("stock_gap", wc_alerts[0]["feature_ids"])
        self.assertNotIn("tr_gap", wc_alerts[0]["feature_ids"])
        ref_exp = [e for e in exps if e["id"] == "REF_2021"]
        self.assertEqual(len(ref_exp), 1)
        self.assertEqual(ref_exp[0]["explanation_type"], "reference_only")
        self.assertEqual(ref_exp[0]["eligibility_status"], "reference_only_unranked")

    def test_evidence_links_distinguish_original_corrected_and_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prov = pd.DataFrame(
                [
                    {
                        "id": "X_2025", "symbol": "X", "fy_end_year": 2025, "basis": "standalone",
                        "field": "trade_receivables", "input_year": 2025, "feature": "tr_gap",
                        "used_for_calculation": True, "raw_value": 0.0, "phase0a1_value": 0.0,
                        "selected_value": 50.0, "latest_selected_value": 50.0,
                        "calculation_value": 50.0, "latest_calculation_value": 50.0,
                        "unit": "consistent", "corrected": True, "verified": False,
                        "direct_supported": False, "unverified_zero": True, "missing_input": False,
                        "bad_field": False, "c3_recalculated": True, "correction_id": "C1",
                        "latest_correction_id": "C1", "latest_version": "C3_TR_v1", "latest_action": "applied",
                        "evidence_key": "", "latest_evidence_key": "", "phase0b_evidence_keys": "",
                        "c3_evidence_keys": "", "c3_evidence_results": "", "latest_evidence_url": "",
                        "latest_evidence_page": "", "latest_source_edition": "",
                    },
                    {
                        "id": "X_2025", "symbol": "X", "fy_end_year": 2025, "basis": "standalone",
                        "field": "cfo", "input_year": 2025, "feature": "ocf_assets",
                        "used_for_calculation": True, "raw_value": 10.0, "phase0a1_value": 10.0,
                        "selected_value": 10.0, "latest_selected_value": 10.0,
                        "calculation_value": 10.0, "latest_calculation_value": 10.0,
                        "unit": "consistent", "corrected": False, "verified": False,
                        "direct_supported": False, "unverified_zero": False, "missing_input": False,
                        "bad_field": False, "c3_recalculated": False, "correction_id": "",
                        "latest_correction_id": "", "latest_version": "", "latest_action": "",
                        "evidence_key": "", "latest_evidence_key": "", "phase0b_evidence_keys": "",
                        "c3_evidence_keys": "", "c3_evidence_results": "", "latest_evidence_url": "",
                        "latest_evidence_page": "", "latest_source_edition": "",
                    },
                ]
            )
            ev = build_evidence_links(root, prov, "dv1")
            tr_row = ev.loc[ev["field"].eq("trade_receivables")].iloc[0]
            self.assertEqual(tr_row["original_extracted_value"], 0.0)
            self.assertEqual(tr_row["corrected_value"], 50.0)
            self.assertEqual(tr_row["verification_status"], "source_supported_correction")
            self.assertEqual(tr_row["source_url"], "")
            self.assertEqual(tr_row["source_availability_status"], "no_source_document_linked")
            cfo_row = ev.loc[ev["field"].eq("cfo")].iloc[0]
            self.assertTrue(pd.isna(cfo_row["corrected_value"]))
            self.assertEqual(cfo_row["verification_status"], "original_dataset_extraction")


class PipelineOrchestrationTests(unittest.TestCase):
    def test_stage_parsing_orders_canonically_and_rejects_unknown(self):
        self.assertEqual(_parse_stages("all"), ["1a", "1b", "1c1", "1c2", "1d"])
        self.assertEqual(_parse_stages("1d,1b,1d"), ["1b", "1d"])
        with self.assertRaises(ValueError):
            _parse_stages("1a,9z")

    def test_dependency_failure_stops_pipeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(FileNotFoundError):
                run_pipeline(root=root, stages="1d")


class RealPhase1DIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = project_root()
        cls.out = cls.root / "analytics" / "phase_1d"
        cls.validation = json.loads((cls.out / "validation_summary.json").read_text(encoding="utf-8"))
        cls.manifest = json.loads((cls.out / "output_manifest.json").read_text(encoding="utf-8"))
        with duckdb.connect() as db:
            cls.summary = db.read_parquet(str(cls.out / "observation_summary.parquet")).df()
            cls.queue = db.read_parquet(str(cls.out / "enriched_primary_queue.parquet")).df()
            cls.alerts = db.read_parquet(str(cls.out / "financial_alerts.parquet")).df()
            cls.questions = db.read_parquet(str(cls.out / "investigation_questions.parquet")).df()
            cls.evidence = db.read_parquet(str(cls.out / "observation_evidence_links.parquet")).df()
            cls.quality = db.read_parquet(str(cls.out / "quality_review_explanations.parquet")).df()
            cls.cases = db.read_parquet(str(cls.out / "historical_case_investigations.parquet")).df()
            cls.orig_queue = db.read_parquet(str(cls.root / "analytics" / "phase_1c1" / "ranked_investigation_candidates.parquet")).df()
            cls.exps = db.read_parquet(str(cls.out / "observation_explanations.parquet")).df()

    def test_baseline_populations_and_versions(self):
        self.assertEqual(self.validation["status"], "passed")
        self.assertEqual(self.validation["explanation_rule_version"], EXPLANATION_RULE_VERSION)
        self.assertEqual(len(self.summary), 1082)
        self.assertEqual(int(self.summary["population_status"].eq("scored_candidate").sum()), 617)
        self.assertEqual(int(self.summary["population_status"].eq("reference_only").sum()), 412)
        self.assertEqual(int(self.summary["population_status"].eq("quality_withheld").sum()), 53)
        self.assertEqual(int(self.summary["core_eligible"].sum()), 1029)
        self.assertEqual(int(self.summary["peer_support_status"].eq("industry_supported").sum()), 353)
        self.assertEqual(int(self.summary["peer_support_status"].eq("pooled_fallback").sum()), 264)
        self.assertEqual(int(self.queue["if_rank"].notna().sum()), 617)
        self.assertEqual(int(self.queue["ridge_prediction_eligible"].sum()), 601)
        self.assertEqual(int((~self.queue["ridge_prediction_eligible"]).sum()), 16)

    def test_primary_ranking_ties_and_non_scored_null_ranks(self):
        self.assertEqual(self.queue["id"].tolist(), self.orig_queue["id"].tolist())
        np.testing.assert_allclose(self.queue["Tail"].to_numpy(dtype=float), self.orig_queue["Tail"].to_numpy(dtype=float), rtol=0, atol=0)
        np.testing.assert_array_equal(self.queue["rank"].to_numpy(dtype=int), self.orig_queue["rank"].to_numpy(dtype=int))
        np.testing.assert_array_equal(self.queue["tie_count"].to_numpy(dtype=int), self.orig_queue["tie_count"].to_numpy(dtype=int))
        np.testing.assert_array_equal(self.queue["tie_start_rank"].to_numpy(dtype=int), self.orig_queue["tie_start_rank"].to_numpy(dtype=int))
        non_scored = self.summary.loc[self.summary["population_status"].ne("scored_candidate")]
        self.assertTrue(non_scored["rank"].isna().all())
        self.assertTrue(self.quality["anomaly_rank"].isna().all())

    def test_working_capital_astra_hold_and_ridge_withholding(self):
        self.assertEqual(int(self.summary["receivables_gap_eligible"].sum()), 9)
        self.assertEqual(int(self.summary["inventory_gap_eligible"].sum()), 12)
        self.assertEqual(int(self.summary["both_working_capital_gaps_eligible"].sum()), 6)
        self.assertEqual(int((self.summary["both_working_capital_gaps_eligible"] & self.summary["core_eligible"]).sum()), 5)
        astra_tr_alerts = self.alerts.loc[
            self.alerts["symbol"].eq("ASTRAMICRO")
            & self.alerts["alert_category"].eq("Working capital")
            & self.alerts["feature_ids"].str.contains("tr_gap", na=False)
        ]
        self.assertTrue(astra_tr_alerts.empty)
        unsup = self.queue.loc[~self.queue["ridge_prediction_eligible"]]
        self.assertEqual(len(unsup), 16)
        self.assertTrue(unsup["ridge_expected_cash_yield"].isna().all())
        self.assertTrue(unsup["ridge_cash_residual"].isna().all())
        self.assertTrue(unsup["ridge_weak_cash_rank"].isna().all())

    def test_join_integrity_cases_and_validate_only(self):
        valid_ids = set(self.summary["id"].astype(str))
        self.assertTrue(set(self.exps["id"].astype(str)) == valid_ids)
        self.assertTrue(set(self.alerts["id"].astype(str)) <= valid_ids)
        self.assertTrue(set(self.evidence["id"].astype(str)) <= valid_ids)
        self.assertTrue(set(self.questions["explanation_id"].astype(str)) <= set(self.alerts["explanation_id"].astype(str)))
        self.assertEqual(len(self.cases), 27)
        self.assertFalse(self.cases["automatic_new_investigation"].any())
        self.assertTrue({"ITC_2025", "E2E_2025", "BIOCON_2023", "CAPLIPOINT_2018", "ASTRAMICRO_2025"}.issubset(set(self.cases["id"])))
        val = validate_existing(self.root)
        self.assertEqual(val["status"], "passed")
        self.assertEqual(val["verified_phase_1d_tables"], 8)

    def test_deterministic_regeneration_byte_for_byte(self):
        with tempfile.TemporaryDirectory() as tmp:
            second = Path(tmp) / "phase_1d_replay"
            generate_1d(root=self.root, output=second)
            for fname, meta in self.manifest["tables"].items():
                self.assertEqual(
                    (self.out / fname).read_bytes(),
                    (second / fname).read_bytes(),
                    f"Non-deterministic output detected in {fname}",
                )
            self.assertEqual(
                (self.out / "validation_summary.json").read_bytes(),
                (second / "validation_summary.json").read_bytes(),
            )
            self.assertEqual(
                (self.out / "output_manifest.json").read_bytes(),
                (second / "output_manifest.json").read_bytes(),
            )


if __name__ == "__main__":
    unittest.main()
