"""Focused tests for Phase 2C SQLite investigation persistence and end-to-end workflow."""
from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from analytics.config import project_root
from backend.app.config import load_settings
from backend.app.investigations.database import SCHEMA_VERSION, init_database, open_transaction
from backend.app.main import create_app


class SQLiteDatabaseUnitTests(unittest.TestCase):
    def test_idempotent_init_version_check_and_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "inv.sqlite3"
            self.assertEqual(init_database(db_path), SCHEMA_VERSION)
            # Repeated initialization is idempotent
            self.assertEqual(init_database(db_path), SCHEMA_VERSION)

            # Verify rollback leaves zero partial rows
            with self.assertRaises(sqlite3.IntegrityError):
                with open_transaction(db_path) as conn:
                    conn.execute(
                        """
                        INSERT INTO investigations (
                            investigation_id, observation_id, investigation_type,
                            review_status, dataset_version, is_archived, created_at, updated_at
                        ) VALUES ('inv_tmp', 'E2E_2025', 'financial_anomaly', 'open', 'dv1', 0, '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z')
                        """
                    )
                    # Force CHECK constraint failure on note content
                    conn.execute(
                        "INSERT INTO investigation_notes (note_id, investigation_id, content, created_at, updated_at) VALUES ('n1', 'inv_tmp', '   ', '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z')"
                    )
            with open_transaction(db_path) as conn:
                cnt = conn.execute("SELECT COUNT(*) FROM investigations").fetchone()[0]
            self.assertEqual(cnt, 0)

            # Incompatible schema version fails explicitly
            with open_transaction(db_path) as conn:
                conn.execute("UPDATE schema_meta SET value = '999' WHERE key = 'schema_version'")
            with self.assertRaises(ValueError):
                init_database(db_path)


class InvestigationAPIIntegrationTests(unittest.TestCase):
    def _make_client(self, db_path: Path):
        settings = load_settings(data_root=project_root(), sqlite_path=db_path)
        app = create_app(settings)
        return TestClient(app)

    def test_full_end_to_end_workflow_and_restart_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "test_investigations.sqlite3"
            # Capture original top-5 ranking before any workflow mutations
            with self._make_client(db_path) as c:
                # 1. Overview
                ov = c.get("/api/v1/overview")
                self.assertEqual(ov.status_code, 200)
                self.assertEqual(ov.json()["populations"]["scored_observations"], 617)
                # 2. Search company
                co = c.get("/api/v1/companies", params={"search": "E2E"})
                self.assertEqual(co.status_code, 200)
                self.assertEqual(co.json()["items"][0]["symbol"], "E2E")
                # 3. History
                hist = c.get("/api/v1/companies/E2E/history")
                self.assertEqual(hist.status_code, 200)
                # 4. Ranked observation
                top_before = [(i["id"], i["rank"], i["Tail"]) for i in c.get("/api/v1/anomalies", params={"budget": 5}).json()["items"]]
                self.assertEqual(len(top_before), 5)
                # 5. Explanations & evidence
                self.assertEqual(c.get("/api/v1/anomalies/E2E_2025/explanations").status_code, 200)
                self.assertEqual(c.get("/api/v1/observations/E2E_2025/evidence").status_code, 200)

                # 6. Create investigation
                created = c.post(
                    "/api/v1/investigations",
                    json={
                        "observation_id": "E2E_2025",
                        "investigation_type": "financial_anomaly",
                        "title": "Asset expansion review",
                        "analyst_summary": "Initial review opened.",
                    },
                )
                self.assertEqual(created.status_code, 201)
                inv = created.json()
                inv_id = inv["investigation_id"]
                self.assertEqual(inv["review_status"], "open")
                self.assertIsNone(inv["review_disposition"])
                self.assertTrue(inv["is_user_authored_state"])

                # 7. Add note
                n_res = c.post(
                    f"/api/v1/investigations/{inv_id}/notes",
                    json={"content": "Check preferential equity proceeds on annual report p110."},
                )
                self.assertEqual(n_res.status_code, 201)
                note = n_res.json()
                note_id = note["note_id"]
                self.assertFalse(note["is_verified_evidence"])

                # Edit note
                n_edit = c.patch(
                    f"/api/v1/investigations/{inv_id}/notes/{note_id}",
                    json={"content": "Updated note: check CWIP and equity proceeds."},
                )
                self.assertEqual(n_edit.status_code, 200)
                self.assertIn("Updated note", n_edit.json()["content"])

                # 8. Update status -> in_review
                u1 = c.patch(f"/api/v1/investigations/{inv_id}", json={"review_status": "in_review"})
                self.assertEqual(u1.status_code, 200)
                self.assertEqual(u1.json()["review_status"], "in_review")

                # Cannot close without disposition
                bad_close = c.patch(f"/api/v1/investigations/{inv_id}", json={"review_status": "closed"})
                self.assertEqual(bad_close.status_code, 400)

                # 9. Update disposition & close
                u2 = c.patch(
                    f"/api/v1/investigations/{inv_id}",
                    json={
                        "review_status": "closed",
                        "review_disposition": "explained_exceptional_event",
                        "analyst_summary": "Expansion reflects equity raise and CWIP.",
                    },
                )
                self.assertEqual(u2.status_code, 200)
                self.assertEqual(u2.json()["review_status"], "closed")
                self.assertEqual(u2.json()["review_disposition"], "explained_exceptional_event")

                # 10. Activity history
                act = c.get(f"/api/v1/investigations/{inv_id}/activity")
                self.assertEqual(act.status_code, 200)
                actions = [a["action_type"] for a in act.json()]
                for expected in ("created", "note_created", "note_updated", "status_changed", "disposition_changed", "summary_updated"):
                    self.assertIn(expected, actions)

            # 11. Restart application with the SAME SQLite file
            with self._make_client(db_path) as c2:
                # 12. Persisted investigation + analytical context survive restart
                det = c2.get(f"/api/v1/investigations/{inv_id}")
                self.assertEqual(det.status_code, 200)
                d = det.json()
                self.assertEqual(d["review_status"], "closed")
                self.assertEqual(d["review_disposition"], "explained_exceptional_event")
                self.assertTrue(d["analytical_context_available"])
                self.assertTrue(d["dataset_version_matches_current"])
                self.assertIsNotNone(d["analytical_context"]["anomaly_detail"])
                self.assertEqual(d["analytical_context"]["anomaly_detail"]["rank"], 2)
                self.assertEqual(len(c2.get(f"/api/v1/investigations/{inv_id}/notes").json()), 1)

                # 13. Primary analytical ranking completely unchanged
                top_after = [(i["id"], i["rank"], i["Tail"]) for i in c2.get("/api/v1/anomalies", params={"budget": 5}).json()["items"]]
                self.assertEqual(top_before, top_after)

    def test_eligibility_duplicates_cross_note_security_and_archival(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "guards.sqlite3"
            with self._make_client(db_path) as c:
                # Reject financial_anomaly on quality_withheld (ITC_2025)
                self.assertEqual(
                    c.post("/api/v1/investigations", json={"observation_id": "ITC_2025", "investigation_type": "financial_anomaly"}).status_code,
                    400,
                )
                # Reject quality_review on scored candidate (E2E_2025)
                self.assertEqual(
                    c.post("/api/v1/investigations", json={"observation_id": "E2E_2025", "investigation_type": "quality_review"}).status_code,
                    400,
                )
                # Reject missing observation (404)
                self.assertEqual(
                    c.post("/api/v1/investigations", json={"observation_id": "NOPE_2099", "investigation_type": "financial_anomaly"}).status_code,
                    404,
                )
                # Valid quality_review on ITC_2025 + scored on E2E_2025
                inv_a = c.post("/api/v1/investigations", json={"observation_id": "ITC_2025", "investigation_type": "quality_review"}).json()["investigation_id"]
                inv_b = c.post("/api/v1/investigations", json={"observation_id": "E2E_2025", "investigation_type": "financial_anomaly"}).json()["investigation_id"]

                # Reject duplicate active investigation (409)
                self.assertEqual(
                    c.post("/api/v1/investigations", json={"observation_id": "E2E_2025", "investigation_type": "financial_anomaly"}).status_code,
                    409,
                )
                # Reject invalid disposition (fraud_confirmed)
                self.assertEqual(
                    c.patch(f"/api/v1/investigations/{inv_b}", json={"review_disposition": "fraud_confirmed"}).status_code,
                    422,
                )
                # Reject blank note
                self.assertEqual(c.post(f"/api/v1/investigations/{inv_a}/notes", json={"content": "   "}).status_code, 422)

                # Create note on inv_a; reject cross-investigation edit/delete via inv_b
                note_a = c.post(f"/api/v1/investigations/{inv_a}/notes", json={"content": "Quality note"}).json()["note_id"]
                self.assertEqual(c.patch(f"/api/v1/investigations/{inv_b}/notes/{note_a}", json={"content": "Hijack"}).status_code, 404)
                self.assertEqual(c.delete(f"/api/v1/investigations/{inv_b}/notes/{note_a}").status_code, 404)

                # Delete note validly from inv_a
                self.assertEqual(c.delete(f"/api/v1/investigations/{inv_a}/notes/{note_a}").status_code, 200)

                # Soft archive inv_b
                arch = c.delete(f"/api/v1/investigations/{inv_b}")
                self.assertEqual(arch.status_code, 200)
                self.assertTrue(arch.json()["is_archived"])
                # Double-archive -> 409; editing archived -> 409; adding note -> 409
                self.assertEqual(c.delete(f"/api/v1/investigations/{inv_b}").status_code, 409)
                self.assertEqual(c.patch(f"/api/v1/investigations/{inv_b}", json={"title": "Nope"}).status_code, 409)
                self.assertEqual(c.post(f"/api/v1/investigations/{inv_b}/notes", json={"content": "Nope"}).status_code, 409)

                # Default list excludes archived; include_archived shows it
                lst_active = c.get("/api/v1/investigations").json()
                self.assertEqual(lst_active["pagination"]["total_items"], 1)
                lst_all = c.get("/api/v1/investigations", params={"include_archived": True}).json()
                self.assertEqual(lst_all["pagination"]["total_items"], 2)

                # Can reopen fresh investigation on same observation after archival
                reopen = c.post("/api/v1/investigations", json={"observation_id": "E2E_2025", "investigation_type": "financial_anomaly"})
                self.assertEqual(reopen.status_code, 201)

    def test_stale_dataset_version_flagged_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "stale.sqlite3"
            init_database(db_path)
            with open_transaction(db_path) as conn:
                conn.execute(
                    """
                    INSERT INTO investigations (
                        investigation_id, observation_id, investigation_type,
                        review_status, dataset_version, is_archived, created_at, updated_at
                    ) VALUES ('inv_old', 'E2E_2025', 'financial_anomaly', 'open', 'old_dv_0', 0, '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z')
                    """
                )
            with self._make_client(db_path) as c:
                det = c.get("/api/v1/investigations/inv_old")
                self.assertEqual(det.status_code, 200)
                body = det.json()
                self.assertTrue(body["analytical_context_available"])
                self.assertFalse(body["dataset_version_matches_current"])
                self.assertIn("old_dv_0", body["stale_reason"])


if __name__ == "__main__":
    unittest.main()
