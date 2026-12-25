import unittest
import numpy as np
import pandas as pd

from analytics.data_catalog import CORE, FEATURES, dataset_path
from analytics.features.pipeline import build


class FrozenResearchReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = build()
        cls.baseline = pd.read_csv(dataset_path("extended_c3")).set_index("id").sort_index()
        cls.f1 = pd.read_csv(dataset_path("f1")).set_index("id").sort_index()
        cls.mask = pd.read_csv(dataset_path("eligibility")).set_index("id").sort_index()

    def test_observation_level_all_features_and_metadata(self):
        result = self.result.extended.set_index("id").sort_index()
        self.assertEqual(result.shape[0], 1082)
        self.assertEqual(result.symbol.nunique(), 335)
        pd.testing.assert_index_equal(result.index, self.baseline.index)
        pd.testing.assert_frame_equal(result[["symbol", "basis", "fy_end_year", "industry"]],
                                      self.baseline[["symbol", "basis", "fy_end_year", "industry"]],
                                      check_dtype=False)
        np.testing.assert_allclose(result[list(FEATURES)], self.baseline[list(FEATURES)],
                                   atol=1e-9, rtol=1e-9, equal_nan=True)
        np.testing.assert_allclose(result[list(CORE)], self.f1[list(CORE)],
                                   atol=1e-9, rtol=1e-9, equal_nan=True)
        self.assertFalse(result.duplicated(["symbol", "basis", "fy_end_year"]).any())
        self.assertTrue(result.company_name.notna().all())
        self.assertTrue(result.industry.notna().all())
        self.assertEqual(self.result.summary["discrepancies"], 0)

    def test_each_gate_and_core_membership(self):
        actual = self.result.eligibility.pivot(index="id", columns="feature", values="eligible").sort_index()
        pd.testing.assert_frame_equal(actual[list(FEATURES)], self.mask[list(FEATURES)],
                                      check_names=False, check_dtype=False)
        expected = self.mask[list(CORE)].all(axis=1)
        core = self.result.core.set_index("id").sort_index()
        pd.testing.assert_index_equal(core.index, self.mask.index[expected])
        np.testing.assert_allclose(core[list(CORE)], self.f1.loc[expected, list(CORE)], rtol=1e-9, atol=1e-9)
        self.assertEqual(len(core), 1029)
        self.assertEqual(core.symbol.nunique(), 325)
        self.assertEqual(int(actual.tr_gap.sum()), 9)
        self.assertEqual(int(actual.stock_gap.sum()), 12)
        self.assertEqual(int((actual.tr_gap & actual.stock_gap).sum()), 6)
        self.assertEqual(int((actual.tr_gap & actual.stock_gap & expected).sum()), 5)

    def test_pat_corrections_and_c3_receivable_hold(self):
        events = self.result.corrections
        self.assertEqual(events.version.value_counts().to_dict(), {"0A.1": 10, "PAT_v1": 2, "C3_TR_v1": 2})
        pat = events.query("version == 'PAT_v1'").set_index("fy_end_year")
        self.assertAlmostEqual(pat.loc[2025, "original_value"], 15103.76)
        self.assertAlmostEqual(pat.loc[2025, "corrected_value"], 35195.61)
        self.assertAlmostEqual(pat.loc[2026, "corrected_value"], 20286.42)
        changes = self.result.correction_changes
        self.assertEqual(len(changes), 7)
        self.assertFalse(changes.feature.isin(CORE).any())
        c3 = self.result.extended.set_index("id")
        self.assertAlmostEqual(c3.loc["ASTRAMICRO_2026", "receivables_growth"], 686.9241 / 782.7582 - 1)
        mask = self.result.eligibility.set_index(["id", "feature"])
        self.assertTrue(mask.loc[("ASTRAMICRO_2026", "tr_gap"), "calculable"])
        self.assertFalse(mask.loc[("ASTRAMICRO_2026", "tr_gap"), "eligible"])
        provenance = self.result.provenance.query("id == 'ASTRAMICRO_2026' and feature == 'tr_gap' and field == 'trade_receivables'")
        self.assertEqual(len(provenance), 2)
        self.assertTrue(provenance.version.eq("C3_TR_v1").all())
        np.testing.assert_allclose(provenance.sort_values("offset").selected_value, [686.9241, 782.7582])
        self.assertTrue(provenance.evidence_url.notna().all())

    def test_registry_roles_and_deferred_contract(self):
        registry = self.result.registry
        self.assertEqual(registry.role.value_counts().to_dict(),
                         {"core": 5, "specialized": 5, "descriptive": 8, "exploratory": 8, "deferred": 7})
        self.assertTrue(registry.query("role == 'deferred'").implemented.eq(False).all())
        self.assertFalse(registry.query("role == 'deferred'").feature.isin(self.result.extended.columns).any())
        self.assertTrue(self.result.coverage.classification_match.all())


if __name__ == "__main__":
    unittest.main()
