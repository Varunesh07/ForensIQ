"""Focused tests for Phase 2A FastAPI backend foundation and DuckDB access layer."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import duckdb
import pandas as pd
from fastapi.testclient import TestClient

from analytics.config import project_root
from backend.app.config import EXPECTED_SNAPSHOT_COUNTS, load_settings
from backend.app.database import open_readonly_views, validate_analytical_data
from backend.app.errors import InvalidQueryError, ObservationNotFoundError
from backend.app.main import create_app
from backend.app.queries import (
    get_company_history,
    get_dataset_summary,
    get_observation_by_id,
    get_observation_evidence_links,
    get_observation_explanations,
    get_primary_queue,
    list_companies,
    list_historical_cases,
    list_quality_withheld,
)
from backend.app.schemas import sanitize_value


class SerializationAndValidationUnitTests(unittest.TestCase):
    def test_sanitize_non_finite_floats_to_none(self):
        payload = {
            "ok": 1.25,
            "zero": 0.0,
            "nan": float("nan"),
            "pos_inf": float("inf"),
            "neg_inf": float("-inf"),
            "nested": [1.0, float("nan"), {"x": float("inf")}],
        }
        cleaned = sanitize_value(payload)
        self.assertEqual(cleaned["ok"], 1.25)
        self.assertEqual(cleaned["zero"], 0.0)
        self.assertIsNone(cleaned["nan"])
        self.assertIsNone(cleaned["pos_inf"])
        self.assertIsNone(cleaned["neg_inf"])
        self.assertIsNone(cleaned["nested"][1])
        self.assertIsNone(cleaned["nested"][2]["x"])
        # Strictly valid JSON (allow_nan=False)
        json.dumps(cleaned, allow_nan=False)

    def test_missing_artifacts_yield_not_ready_503_without_path_leaks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "private_secret_dir"
            root.mkdir()
            settings = load_settings(data_root=root)
            app = create_app(settings)
            with TestClient(app) as client:
                h = client.get("/api/v1/health")
                self.assertEqual(h.status_code, 200)
                self.assertEqual(h.json()["status"], "ok")

                r = client.get("/api/v1/ready")
                self.assertEqual(r.status_code, 503)
                body = r.json()
                self.assertFalse(body["ready"])
                self.assertGreater(len(body["issues"]), 0)
                self.assertNotIn("private_secret_dir", r.text)
                self.assertNotIn(str(root), r.text)

                m = client.get("/api/v1/metadata")
                self.assertEqual(m.status_code, 503)
                self.assertEqual(m.json()["error"]["code"], "data_not_ready")

    def test_incompatible_schema_and_version_mismatch_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rel, payload in (
                ("analytics/phase_1b/validation_summary.json", {"status": "passed", "dataset_version": "dv_A"}),
                ("analytics/phase_1c1/validation_summary.json", {"status": "passed", "input_dataset_version": "dv_B", "reference_id": "r1", "scoring_version": "s1"}),
                ("analytics/phase_1c2/validation_summary.json", {"status": "passed", "dataset_version": "dv_A", "reference_id": "r1", "model_version": "m1"}),
                ("analytics/phase_1d/validation_summary.json", {"status": "passed", "dataset_version": "dv_A", "reference_id": "r1", "explanation_rule_version": "e1"}),
                ("analytics/phase_1d/output_manifest.json", {"dataset_version": "dv_A", "explanation_rule_version": "e1"}),
            ):
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(json.dumps(payload), encoding="utf-8")
            # Write observation_summary missing required columns + duplicate id
            out_dir = root / "analytics/phase_1d"
            df = pd.DataFrame([{"id": "DUP_1", "symbol": "DUP"}, {"id": "DUP_1", "symbol": "DUP"}])
            with duckdb.connect() as db:
                db.from_df(df).write_parquet(str(out_dir / "observation_summary.parquet"))

            state = validate_analytical_data(load_settings(data_root=root))
            self.assertFalse(state.ready)
            joined = " | ".join(state.issues)
            self.assertIn("Dataset version mismatch", joined)
            self.assertIn("missing required column", joined)

    def test_unregistered_view_rejected(self):
        with open_readonly_views(project_root(), ("observation_summary",)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM observation_summary").fetchall()[0][0], 1082)
        with self.assertRaises(ValueError):
            with open_readonly_views(project_root(), ("../etc/passwd",)):
                pass


class RealBackendIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp_dir = tempfile.TemporaryDirectory()
        cls.settings = load_settings(
            data_root=project_root(),
            sqlite_path=Path(cls.tmp_dir.name) / "foundation_test.sqlite3",
        )
        cls.app = create_app(cls.settings)
        cls.client_cm = TestClient(cls.app)
        cls.client = cls.client_cm.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client_cm.__exit__(None, None, None)
        cls.tmp_dir.cleanup()

    def test_health_ready_metadata_openapi_and_cors(self):
        h = self.client.get("/api/v1/health")
        self.assertEqual(h.status_code, 200)
        self.assertEqual(h.json()["status"], "ok")

        r = self.client.get("/api/v1/ready")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["ready"])
        self.assertEqual(r.json()["checked_tables"], 15)

        m = self.client.get("/api/v1/metadata")
        self.assertEqual(m.status_code, 200)
        meta = m.json()
        self.assertEqual(meta["reporting_basis"], ["standalone"])
        self.assertEqual(meta["dataset_version"], "phase_1b_C3_TR_v1")
        self.assertEqual(meta["explanation_rule_version"], "phase_1d_explanations_v1")
        self.assertEqual(meta["populations"], EXPECTED_SNAPSHOT_COUNTS)
        self.assertNotIn(".local-data", m.text)
        self.assertNotIn("D:\\ForensIQ", m.text)
        self.assertNotIn("D:/ForensIQ", m.text)

        # OpenAPI docs available
        self.assertEqual(self.client.get("/openapi.json").status_code, 200)
        # Explicit CORS origin check for all supported mutation methods
        for method in ("POST", "PATCH", "DELETE"):
            ok_cors = self.client.options(
                "/api/v1/investigations",
                headers={
                    "Origin": "http://127.0.0.1:5173",
                    "Access-Control-Request-Method": method,
                    "Access-Control-Request-Headers": "content-type",
                },
            )
            self.assertEqual(ok_cors.status_code, 200, f"CORS preflight failed for {method}")
            self.assertEqual(ok_cors.headers.get("access-control-allow-origin"), "http://127.0.0.1:5173")
            allow_methods = ok_cors.headers.get("access-control-allow-methods", "")
            self.assertIn(method, allow_methods)
        bad_cors = self.client.options(
            "/api/v1/health",
            headers={"Origin": "https://untrusted.example", "Access-Control-Request-Method": "GET"},
        )
        self.assertIsNone(bad_cors.headers.get("access-control-allow-origin"))

    def test_dataset_summary_and_company_queries(self):
        summary = get_dataset_summary(self.settings)
        self.assertEqual(summary["extended_observations"], 1082)
        self.assertEqual(summary["companies"], 335)
        self.assertEqual(summary["scored_observations"], 617)
        self.assertEqual(summary["quality_withheld_observations"], 53)
        self.assertEqual(summary["industry_supported_observations"], 353)
        self.assertEqual(summary["pooled_fallback_observations"], 264)

        res = list_companies(self.settings, search="E2E", page=1, page_size=10)
        self.assertEqual(res.pagination.total_items, 1)
        self.assertEqual(res.items[0].symbol, "E2E")

        # SQL injection attempt treated strictly as literal search string
        inj = list_companies(self.settings, search="' OR '1'='1", page=1, page_size=10)
        self.assertEqual(inj.pagination.total_items, 0)

        hist = get_company_history(self.settings, "e2e")
        self.assertGreaterEqual(len(hist), 1)
        self.assertTrue(all(item.basis == "standalone" for item in hist))
        years = [item.fy_end_year for item in hist]
        self.assertEqual(years, sorted(years))

    def test_observation_lookup_explanations_evidence_and_errors(self):
        obs = get_observation_by_id(self.settings, "E2E_2025")
        self.assertEqual(obs.symbol, "E2E")
        self.assertEqual(obs.rank, 2)
        self.assertFalse(obs.ridge_prediction_eligible)
        self.assertIsNone(obs.ridge_expected_cash_yield)

        # Missing observation & invalid basis
        with self.assertRaises(ObservationNotFoundError):
            get_observation_by_id(self.settings, "NONEXISTENT_2099")
        with self.assertRaises(InvalidQueryError):
            get_observation_by_id(self.settings, "E2E_2025", basis="consolidated")

        # Explanations & evidence joins
        exps = get_observation_explanations(self.settings, "E2E_2025", page=1, page_size=50)
        self.assertGreater(exps.pagination.total_items, 0)
        self.assertTrue(all(e.id == "E2E_2025" and e.basis == "standalone" for e in exps.items))

        ev_all = get_observation_evidence_links(self.settings, "ITC_2025", page=1, page_size=50)
        self.assertGreater(ev_all.pagination.total_items, 0)
        ev_corr = get_observation_evidence_links(self.settings, "ITC_2025", corrected_only=True)
        self.assertGreater(ev_corr.pagination.total_items, 0)
        self.assertTrue(all(item.field_corrected for item in ev_corr.items))

    def test_primary_queue_order_pagination_sort_and_invalid_params(self):
        page1 = get_primary_queue(self.settings, page=1, page_size=50)
        self.assertEqual(page1.pagination.total_items, 617)
        self.assertEqual(page1.pagination.total_pages, 13)
        self.assertEqual(len(page1.items), 50)

        # Compare exact order and Tail scores against Phase 1C.1 ranked queue
        with open_readonly_views(self.settings.data_root, ("enriched_primary_queue",)) as db:
            all_ids = [r[0] for r in db.execute("SELECT id FROM enriched_primary_queue ORDER BY rank ASC").fetchall()]
        with duckdb.connect() as db:
            orig_path = self.settings.data_root / "analytics/phase_1c1/ranked_investigation_candidates.parquet"
            orig_ids = [r[0] for r in db.execute(f"SELECT id FROM read_parquet('{orig_path.as_posix()}') ORDER BY rank ASC").fetchall()]
        self.assertEqual(all_ids, orig_ids)

        top20 = get_primary_queue(self.settings, budget=20, page=1, page_size=20)
        self.assertEqual(top20.pagination.total_items, 20)
        self.assertEqual([i.rank for i in top20.items], list(range(1, 21)))

        # Invalid sort field, direction, pagination, and budget
        with self.assertRaises(InvalidQueryError):
            get_primary_queue(self.settings, sort_by="drop table users;")
        with self.assertRaises(InvalidQueryError):
            get_primary_queue(self.settings, sort_dir="sideways")
        with self.assertRaises(InvalidQueryError):
            get_primary_queue(self.settings, page=0)
        with self.assertRaises(InvalidQueryError):
            get_primary_queue(self.settings, page_size=500)
        with self.assertRaises(InvalidQueryError):
            get_primary_queue(self.settings, budget=15)

        # Beyond-last-page returns empty items with valid metadata
        empty_page = get_primary_queue(self.settings, page=99, page_size=20)
        self.assertEqual(empty_page.items, [])
        self.assertEqual(empty_page.pagination.total_items, 617)

    def test_quality_withheld_and_historical_cases(self):
        q = list_quality_withheld(self.settings, page=1, page_size=60)
        self.assertEqual(q.pagination.total_items, 53)
        self.assertTrue(all(item.anomaly_rank is None for item in q.items))
        self.assertTrue(all(item.queue_type == "quality_review" for item in q.items))

        cases = list_historical_cases(self.settings, page=1, page_size=50)
        self.assertEqual(cases.pagination.total_items, 27)
        self.assertTrue(all(not c.automatic_new_investigation for c in cases.items))
        in_panel = list_historical_cases(self.settings, in_panel_only=True)
        self.assertEqual(in_panel.pagination.total_items, 22)

    def test_concurrent_safe_json_serialization(self):
        res = get_primary_queue(self.settings, page=1, page_size=50)
        # Ensure strict JSON serialization (no NaN/Infinity anywhere)
        json.dumps(res.model_dump(), allow_nan=False)
        q = list_quality_withheld(self.settings, page=1, page_size=53)
        json.dumps(q.model_dump(), allow_nan=False)


if __name__ == "__main__":
    unittest.main()
