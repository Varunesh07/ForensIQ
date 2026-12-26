"""Focused HTTP endpoint tests for Phase 2B analytical APIs."""
from __future__ import annotations

import json
import tempfile
import unittest

import duckdb
from fastapi.testclient import TestClient

from analytics.config import project_root
from backend.app.config import load_settings
from backend.app.main import create_app


class Phase2BAnalyticalAPITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = project_root()
        cls.tmp_dir = tempfile.TemporaryDirectory()
        cls.settings = load_settings(data_root=cls.root, sqlite_path=f"{cls.tmp_dir.name}/api_test.sqlite3")
        cls.app = create_app(cls.settings)
        cls.client_cm = TestClient(cls.app)
        cls.client = cls.client_cm.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client_cm.__exit__(None, None, None)
        cls.tmp_dir.cleanup()

    def _assert_no_private_paths(self, text: str) -> None:
        self.assertNotIn(".local-data", text)
        self.assertNotIn("D:\\ForensIQ", text)
        self.assertNotIn("D:/ForensIQ", text)

    def test_overview_trends_and_distributions_match_tables(self):
        r = self.client.get("/api/v1/overview")
        self.assertEqual(r.status_code, 200)
        self._assert_no_private_paths(r.text)
        ov = r.json()
        self.assertEqual(ov["feed_type"], "historical_offline_snapshot")
        self.assertEqual(ov["populations"]["extended_observations"], 1082)
        self.assertEqual(ov["populations"]["companies"], 335)
        self.assertEqual(ov["populations"]["scored_observations"], 617)
        self.assertEqual(ov["populations"]["reference_only_observations"], 412)
        self.assertEqual(ov["populations"]["quality_withheld_observations"], 53)
        self.assertEqual(ov["populations"]["industry_supported_observations"], 353)
        self.assertEqual(ov["populations"]["pooled_fallback_observations"], 264)
        self.assertEqual(ov["populations"]["scored_with_at_least_one_alert"], 609)
        self.assertEqual(ov["ties"]["tied_observations"], 561)
        self.assertEqual(ov["alerts"]["totals"]["alert_records"], 2934)
        self.assertLess(ov["alerts"]["totals"]["distinct_companies"], ov["alerts"]["totals"]["alert_records"])
        self.assertEqual(ov["evidence_coverage"]["total_links"], 15862)
        self.assertEqual(ov["evidence_coverage"]["unlinked_links"], 15358)
        self.assertEqual(ov["models"]["isolation_forest_scored"], 617)
        self.assertEqual(ov["models"]["ridge_supported_predictions"], 601)
        self.assertEqual(ov["models"]["ridge_unsupported_predictions"], 16)

        t = self.client.get("/api/v1/overview/trends")
        self.assertEqual(t.status_code, 200)
        years = t.json()["years"]
        self.assertEqual([y["fy_end_year"] for y in years], list(range(2018, 2027)))
        self.assertEqual(sum(y["total_observations"] for y in years), 1082)

        d = self.client.get("/api/v1/overview/distributions")
        self.assertEqual(d.status_code, 200)
        dist = d.json()
        self.assertEqual(sum(b["observations"] for b in dist["primary_tail_histogram"]), 617)
        self.assertEqual(sum(a["observations"] for a in dist["top20_agreement_distribution"]), 617)

    def test_company_explorer_history_observations_and_peers(self):
        r = self.client.get("/api/v1/companies", params={"search": "E2E"})
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data["pagination"]["total_items"], 1)
        self.assertEqual(data["items"][0]["symbol"], "E2E")
        self.assertNotIn("industry", data["items"][0])

        det = self.client.get("/api/v1/companies/e2e")
        self.assertEqual(det.status_code, 200)
        self.assertEqual(det.json()["basis"], "standalone")
        self.assertFalse(det.json()["interpolation_applied"])

        hist = self.client.get("/api/v1/companies/E2E/history")
        self.assertEqual(hist.status_code, 200)
        items = hist.json()["items"]
        self.assertEqual([i["fy_end_year"] for i in items], sorted(i["fy_end_year"] for i in items))

        obs = self.client.get("/api/v1/companies/E2E/observations", params={"page": 1, "page_size": 10})
        self.assertEqual(obs.status_code, 200)
        self.assertGreaterEqual(obs.json()["pagination"]["total_items"], 1)

        peers = self.client.get("/api/v1/companies/E2E/peers")
        self.assertEqual(peers.status_code, 200)
        comps = peers.json()["comparisons"]
        self.assertGreater(len(comps), 0)
        # E2E_2025 uses pooled fallback — must NOT claim industry comparison or leak industry label
        e2e25 = [c for c in comps if c["id"] == "E2E_2025"]
        self.assertTrue(all(c["reference_population_type"] == "pooled_fallback" for c in e2e25))
        self.assertTrue(all("industry" not in c for c in comps))

        # Invalid company returns 404
        self.assertEqual(self.client.get("/api/v1/companies/NO_SUCH_CO").status_code, 404)

    def test_anomalies_global_rank_preservation_ties_and_filtered_position(self):
        # Filtered by FY2025 keeps global_rank intact and provides separate filtered_position
        r = self.client.get("/api/v1/anomalies", params={"fy_end_year": 2025, "page": 1, "page_size": 20})
        self.assertEqual(r.status_code, 200)
        items = r.json()["items"]
        self.assertGreater(len(items), 0)
        self.assertEqual([i["filtered_position"] for i in items], list(range(1, len(items) + 1)))
        self.assertEqual(items[0]["global_rank"], items[0]["rank"])
        # At least one item has global rank != filtered_position (BIOCON_2023 is rank 1, not FY2025)
        self.assertTrue(any(i["global_rank"] != i["filtered_position"] for i in items))

        # Compare top-20 exact order directly against Phase 1C.1 Parquet table
        top20 = self.client.get("/api/v1/anomalies", params={"budget": 20, "page": 1, "page_size": 20}).json()["items"]
        with duckdb.connect() as db:
            p = self.root / "analytics/phase_1c1/ranked_investigation_candidates.parquet"
            orig = db.execute(
                f"SELECT id, CAST(rank AS INTEGER), CAST(tie_count AS INTEGER) FROM read_parquet('{p.as_posix()}') ORDER BY rank ASC LIMIT 20"
            ).fetchall()
        self.assertEqual([(i["id"], i["global_rank"], i["tie_count"]) for i in top20], orig)

        # Validation errors on invalid params
        self.assertEqual(self.client.get("/api/v1/anomalies", params={"budget": 99}).status_code, 400)
        self.assertEqual(self.client.get("/api/v1/anomalies", params={"sort_by": "bad_col"}).status_code, 400)
        self.assertEqual(self.client.get("/api/v1/anomalies", params={"peer_support_status": "bogus"}).status_code, 400)
        self.assertEqual(self.client.get("/api/v1/anomalies", params={"fy_end_year": 1999}).status_code, 422)

    def test_anomaly_detail_models_explanations_and_questions(self):
        # Unsupported RidgePlus observation (E2E_2025) -> operational predictions MUST be null
        det = self.client.get("/api/v1/anomalies/E2E_2025")
        self.assertEqual(det.status_code, 200)
        body = det.json()
        self.assertEqual(body["rank"], 2)
        self.assertEqual(len(body["feature_contributions"]), 5)
        self.assertIsNone(body["ridge_expected_cash_yield"])

        mods = self.client.get("/api/v1/anomalies/E2E_2025/models")
        self.assertEqual(mods.status_code, 200)
        m = mods.json()
        self.assertEqual(len(m["isolation_forest"]["median_replacement_diagnostics"]), 5)
        self.assertIn("non-causal", m["isolation_forest"]["limitation"])
        rg = m["ridge_cash"]["summary"]
        self.assertFalse(rg["ridge_prediction_eligible"])
        self.assertIsNone(rg["ridge_expected_cash_yield"])
        self.assertIsNone(rg["ridge_cash_residual"])
        self.assertIsNone(rg["ridge_weak_cash_rank"])
        json.dumps(m, allow_nan=False)

        # Supported RidgePlus observation (MANORAMA_2024)
        man = self.client.get("/api/v1/anomalies/MANORAMA_2024/models").json()
        self.assertTrue(man["ridge_cash"]["summary"]["ridge_prediction_eligible"])
        self.assertIsNotNone(man["ridge_cash"]["summary"]["ridge_expected_cash_yield"])
        self.assertEqual(man["ridge_cash"]["summary"]["ridge_weak_cash_rank"], 1)

        exps = self.client.get("/api/v1/anomalies/E2E_2025/explanations", params={"explanation_type": "statistical_feature"})
        self.assertEqual(exps.status_code, 200)
        self.assertEqual(exps.json()["pagination"]["total_items"], 5)

        qs = self.client.get("/api/v1/anomalies/E2E_2025/questions")
        self.assertEqual(qs.status_code, 200)
        self.assertGreater(qs.json()["total_questions"], 0)
        self.assertTrue(all(not q["is_verified_finding"] for q in qs.json()["items"]))

        # Withheld observation is NOT in /anomalies/{id} -> returns 404
        self.assertEqual(self.client.get("/api/v1/anomalies/ITC_2025").status_code, 404)

    def test_general_observation_and_evidence_endpoints(self):
        # Reference-only row has strictly null anomaly ranks
        with duckdb.connect() as db:
            p = self.root / "analytics/phase_1d/observation_summary.parquet"
            ref_id = db.execute(f"SELECT id FROM read_parquet('{p.as_posix()}') WHERE population_status='reference_only' LIMIT 1").fetchall()[0][0]
        ref_obs = self.client.get(f"/api/v1/observations/{ref_id}")
        self.assertEqual(ref_obs.status_code, 200)
        self.assertEqual(ref_obs.json()["population_status"], "reference_only")
        self.assertIsNone(ref_obs.json()["rank"])
        self.assertIsNone(ref_obs.json()["Tail"])

        # Quality-withheld row also accessible with null rank
        itc = self.client.get("/api/v1/observations/ITC_2025")
        self.assertEqual(itc.status_code, 200)
        self.assertEqual(itc.json()["population_status"], "quality_withheld")
        self.assertIsNone(itc.json()["rank"])

        # Evidence list + single evidence detail
        ev = self.client.get("/api/v1/observations/ASTRAMICRO_2025/evidence", params={"corrected_only": True})
        self.assertEqual(ev.status_code, 200)
        self.assertGreater(ev.json()["pagination"]["total_items"], 0)
        eid = ev.json()["items"][0]["evidence_link_id"]
        one = self.client.get(f"/api/v1/evidence/{eid}")
        self.assertEqual(one.status_code, 200)
        self._assert_no_private_paths(one.text)
        self.assertTrue(one.json()["field_corrected"])
        self.assertEqual(self.client.get("/api/v1/evidence/NO_SUCH_EV").status_code, 404)

    def test_data_quality_cases_and_research_endpoints(self):
        dq = self.client.get("/api/v1/data-quality")
        self.assertEqual(dq.status_code, 200)
        self.assertEqual(dq.json()["quality_withheld_observations"], 53)
        self.assertEqual(dq.json()["anomaly_ranks_assigned"], 0)

        dq_obs = self.client.get("/api/v1/data-quality/observations", params={"page_size": 60})
        self.assertEqual(dq_obs.status_code, 200)
        self.assertEqual(dq_obs.json()["pagination"]["total_items"], 53)
        self.assertTrue(all(i["anomaly_rank"] is None for i in dq_obs.json()["items"]))

        dq_one = self.client.get("/api/v1/data-quality/observations/ITC_2025")
        self.assertEqual(dq_one.status_code, 200)
        self.assertIsNone(dq_one.json()["anomaly_rank"])
        self.assertIsInstance(dq_one.json()["feature_restriction_details"], list)

        corr = self.client.get("/api/v1/data-quality/corrections")
        self.assertEqual(corr.status_code, 200)
        self.assertEqual(corr.json()["total_corrections"], 14)

        cases = self.client.get("/api/v1/cases", params={"in_panel_only": False})
        self.assertEqual(cases.status_code, 200)
        self.assertEqual(cases.json()["pagination"]["total_items"], 27)
        one_case = self.client.get("/api/v1/cases/case_0a1_CAPLIPOINT_2018")
        self.assertEqual(one_case.status_code, 200)
        self.assertFalse(one_case.json()["in_application_panel"])
        self.assertFalse(one_case.json()["automatic_new_investigation"])
        self.assertEqual(self.client.get("/api/v1/cases/NO_SUCH_CASE").status_code, 404)

        rs = self.client.get("/api/v1/research/summary")
        self.assertEqual(rs.status_code, 200)
        self.assertFalse(rs.json()["split_methodology"]["point_in_time_claim"])
        self.assertEqual(len(rs.json()["application_cash_evaluation"]), 4)

        rm = self.client.get("/api/v1/research/models")
        self.assertEqual(rm.status_code, 200)
        self.assertEqual(len(rm.json()["model_roles"]), 19)

        rexp = self.client.get("/api/v1/research/experiments", params={"page": 1, "page_size": 25})
        self.assertEqual(rexp.status_code, 200)
        self.assertEqual(rexp.json()["pagination"]["total_items"], 368)
        self.assertEqual(rexp.json()["evaluation_type"], "archived_synthetic_injection_experiments")
        json.dumps(rexp.json(), allow_nan=False)

        rlim = self.client.get("/api/v1/research/limitations")
        self.assertEqual(rlim.status_code, 200)
        self.assertEqual(len(rlim.json()["remaining_limitations"]), 12)
        self.assertEqual(len(rlim.json()["unsupported_features"]), 7)


if __name__ == "__main__":
    unittest.main()
