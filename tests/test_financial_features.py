import unittest

import numpy as np
import pandas as pd

from analytics.data_catalog import CORE, FEATURES
from analytics.features.calculations import calculate_core, calculate_extended, safe_ratio
from analytics.features.eligibility import evaluate_base, apply_eligibility, validate_working_capital
from analytics.features.inputs import align_inputs, amount_matrices, apply_receivables_corrections, select_correction
from analytics.features.registry import (
    S, P, A, C, E, CA, CL, R, I, K, T, F, REQUIRED_FIELDS, DIRECT_FIELD_FEATURES,
)


CURRENT = {S: 120.0, P: 12.0, A: 200.0, C: 20.0, E: 80.0, CA: 70.0, CL: 35.0,
           R: 30.0, I: 40.0, K: -5.0, T: 15.0, F: 3.0}
PRIOR = {S: 100.0, A: 180.0, E: 70.0, R: 20.0, I: 25.0}


def amounts(current=None, prior=None):
    now = {**CURRENT, **(current or {})}
    before = {**PRIOR, **(prior or {})}
    return pd.DataFrame([now], index=["TEST_2024"]), pd.DataFrame([before], index=["TEST_2024"])


def synthetic_panel():
    panel = pd.DataFrame([dict(id="TEST_2024", symbol="TEST", basis="standalone", fy_end_year=2024,
                               review_scope=False, phase0b_pat_change=False)]).set_index("id", drop=False)
    rows = []
    for year, fields in ((2024, CURRENT), (2023, PRIOR)):
        for field in REQUIRED_FIELDS:
            value = fields.get(field, np.nan)
            rows.append(dict(symbol="TEST", basis="standalone", fy_end_year=year, field=field,
                             fy=f"{year-1}-{year}", phase0a1_value=value, selected_value=value,
                             higher=True, future=False, direct_supported=True))
    quality = pd.DataFrame([dict(id="TEST_2024", feature=f, higher=True)
                            for f in FEATURES if f not in DIRECT_FIELD_FEATURES])
    return panel, pd.DataFrame(rows), quality


class CalculationTests(unittest.TestCase):
    def test_core_uses_average_assets_and_signed_profit_cash(self):
        current, prior = amounts({P: -10.0, C: -15.0, A: 200.0}, {A: 100.0})
        result = calculate_core(current, prior).values.iloc[0]
        self.assertEqual(set(result.index), set(CORE))
        expected = {"sales_growth": .2, "net_margin": -10 / 120, "asset_growth": 1.,
                    "ocf_assets": -15 / 200, "accruals": 5 / 150}
        for feature, value in expected.items():
            self.assertAlmostEqual(result[feature], value)

    def test_all_26_approved_formulas(self):
        current, prior = amounts()
        result = calculate_extended(current, prior).values.iloc[0]
        expected = {
            "sales_growth": .2, "net_margin": .1, "asset_growth": 20 / 180,
            "ocf_assets": .1, "accruals": -8 / 190, "ROA": 12 / 190, "ROE": 12 / 75,
            "current_ratio": 2., "ocf_margin": 20 / 120, "cash_conversion": 20 / 12,
            "receivables_growth": .5, "inventory_growth": .6, "receivable_days": 365 * 30 / 120,
            "fcf_margin": 15 / 120, "tr_gap": .3, "stock_gap": .4, "days_change": 365 * (.25 - .2),
            "asset_turnover": 120 / 190, "equity_assets": .4, "nwc_assets": .175,
            "ocf_closing_cl": 20 / 35, "pbt_margin": .125, "finance_cost_sales": .025,
            "capex_sales": 5 / 120, "inventory_assets": .2, "receivables_assets": .15,
        }
        self.assertEqual(set(expected), set(result.index))
        for name, value in expected.items():
            self.assertAlmostEqual(result[name], value, msg=name)

    def test_zero_missing_signed_and_tiny_bases(self):
        current, prior = amounts({S: 0., P: -12., C: np.nan, K: 2., F: -3., E: -80.},
                                 {A: -180., R: 0., I: .0001})
        result = calculate_extended(current, prior)
        row = result.values.iloc[0]
        for name in ("net_margin", "cash_conversion", "ocf_assets", "accruals", "ROA",
                     "ROE", "asset_growth", "receivables_growth", "fcf_margin", "finance_cost_sales"):
            self.assertTrue(pd.isna(row[name]), name)
        self.assertTrue(np.isfinite(row.inventory_growth))
        self.assertTrue(result.small_base.iloc[0].inventory_growth)
        self.assertGreater(row.inventory_growth, 1000)
        self.assertTrue(pd.isna(row.tr_gap))
        ratio = safe_ratio(pd.Series([-3., 0., 1., np.nan, 2.]), pd.Series([2., 2., 0., 2., np.inf]))
        np.testing.assert_allclose(ratio, [-1.5, 0., np.nan, np.nan, np.nan], equal_nan=True)

    def test_signed_capex_and_finance_cost_restrictions(self):
        current, prior = amounts({K: 5., F: -3.})
        result = calculate_extended(current, prior)
        self.assertEqual(result.reason.iloc[0].capex_sales, "capex_sign")
        self.assertEqual(result.reason.iloc[0].fcf_margin, "capex_sign")
        self.assertEqual(result.reason.iloc[0].finance_cost_sales, "finance_cost_sign")
        self.assertTrue(pd.isna(result.values.iloc[0].capex_sales))


class InputAndEligibilityTests(unittest.TestCase):
    def test_prior_year_gap_and_basis_separation(self):
        panel, fields, _ = synthetic_panel()
        # No standalone FY2023, but a consolidated FY2023 and standalone FY2022 exist.
        earlier = fields.loc[fields.fy_end_year.eq(2023)].assign(fy_end_year=2022, fy="2021-2022")
        consolidated = fields.loc[fields.fy_end_year.eq(2023)].assign(basis="consolidated")
        combined = pd.concat([fields.loc[fields.fy_end_year.eq(2024)], earlier, consolidated])
        aligned = align_inputs(panel, combined)
        current, prior = amount_matrices(aligned, panel.index)
        self.assertTrue(prior.isna().all().all())
        result = calculate_core(current, prior).values.iloc[0]
        self.assertTrue(pd.isna(result.sales_growth))
        self.assertTrue(pd.isna(result.asset_growth))
        self.assertTrue(pd.isna(result.accruals))
        self.assertAlmostEqual(result.net_margin, 0.1)

    def test_invalid_fiscal_labels_and_duplicate_keys(self):
        panel, fields, _ = synthetic_panel()
        fields.loc[fields.fy_end_year.eq(2023), "fy"] = "2021-2023"
        aligned = align_inputs(panel, fields)
        self.assertFalse(aligned.loc[aligned.offset.eq(1), "period_valid"].any())
        with self.assertRaisesRegex(ValueError, "duplicate"):
            align_inputs(pd.concat([panel, panel]), fields)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            align_inputs(panel, pd.concat([fields, fields.iloc[[0]]]))
        duplicate_company_year = panel.copy()
        duplicate_company_year["id"] = "ANOTHER_ID"
        with self.assertRaisesRegex(ValueError, "duplicate"):
            align_inputs(pd.concat([panel, duplicate_company_year]), fields)

    def test_field_quality_and_provisional_eligibility(self):
        panel, fields, prior_gate = synthetic_panel()
        aligned = align_inputs(panel, fields)
        base, checks, _ = evaluate_base(panel, aligned, prior_gate)
        checks = checks.assign(value=checks.base_value, calculable=checks.base_calculable,
                               c3_recalculated=False)
        wc = pd.DataFrame([
            {"id": "TEST_2024", "feature": "tr_gap", "source_supported_example": True},
            {"id": "TEST_2024", "feature": "stock_gap", "source_supported_example": False},
        ])
        eligible = apply_eligibility(panel, checks, wc, set()).set_index("feature")
        self.assertTrue(eligible.loc[list(CORE), "eligible"].all())
        self.assertTrue(eligible.loc["tr_gap", "eligible"])
        self.assertTrue(eligible.loc["stock_gap", "calculable"])
        self.assertFalse(eligible.loc["stock_gap", "eligible"])
        self.assertEqual(eligible.loc["ROA", "eligibility_state"], "descriptive_only")
        self.assertEqual(eligible.loc["ROE", "eligibility_state"], "exploratory_only")
        # A legitimate extreme value remains calculable and is gated by the same
        # documented rules, without magnitude-based rejection.
        extreme = fields.copy()
        extreme.loc[(extreme.fy_end_year.eq(2024)) & extreme.field.eq(S),
                    ["phase0a1_value", "selected_value"]] = 1_000_000
        extreme_values, extreme_checks, _ = evaluate_base(panel, align_inputs(panel, extreme), prior_gate)
        self.assertGreater(extreme_values.loc["TEST_2024", "sales_growth"], 100)
        self.assertTrue(extreme_checks.set_index("feature").loc["sales_growth", "base_calculable"])
        fields.loc[(fields.fy_end_year.eq(2024)) & fields.field.eq(P), "higher"] = False
        bad, flags, _ = evaluate_base(panel, align_inputs(panel, fields), prior_gate)
        self.assertTrue(pd.isna(bad.iloc[0].net_margin))
        self.assertEqual(flags.set_index("feature").loc["net_margin", "base_reason"], "field_quality")

    def test_past_repair_and_small_base_withhold_calculable_values(self):
        panel, fields, prior_gate = synthetic_panel()
        fields.loc[(fields.fy_end_year.eq(2023)) & fields.field.eq(S), "future"] = True
        fields.loc[(fields.fy_end_year.eq(2023)) & fields.field.eq(R),
                   ["phase0a1_value", "selected_value"]] = .00001
        base, checks, _ = evaluate_base(panel, align_inputs(panel, fields), prior_gate)
        checks = checks.assign(value=checks.base_value, calculable=checks.base_calculable,
                               c3_recalculated=False)
        wc = pd.DataFrame([{"id": "TEST_2024", "feature": "tr_gap", "source_supported_example": True}])
        result = apply_eligibility(panel, checks, wc, set()).set_index("feature")
        self.assertTrue(result.loc["sales_growth", "calculable"])
        self.assertFalse(result.loc["sales_growth", "eligible"])
        self.assertTrue(result.loc["sales_growth", "input_future"])
        self.assertTrue(result.loc["tr_gap", "small_base"])
        self.assertFalse(result.loc["tr_gap", "eligible"])

    def test_common_edition_gate_requires_four_confirmed_inputs(self):
        panel, fields, prior_gate = synthetic_panel()
        aligned = align_inputs(panel, fields)
        values, _, _ = evaluate_base(panel, aligned, prior_gate)
        current, _ = amount_matrices(aligned, panel.index)
        evidence = pd.DataFrame([
            dict(id="TEST_2024", key="filing", slot=slot, field=field, fy=year,
                 symbol="TEST", basis="standalone", normalized_crore=amount, result="confirmed match")
            for slot, field, year, amount in [
                ("sales", S, 2024, 120.), ("prev_sales", S, 2023, 100.),
                ("receivables", R, 2024, 30.), ("prior_receivables", R, 2023, 20.),
            ]
        ])
        historical = pd.DataFrame([dict(id="TEST_2024", feature="tr_gap", key="filing")])
        result = validate_working_capital(panel, values, current, evidence, historical).iloc[0]
        self.assertTrue(result.source_supported_example)
        self.assertAlmostEqual(result.source_gap, .3)
        evidence.loc[0, "result"] = "comparative difference"
        held = validate_working_capital(panel, values, current, evidence, historical).iloc[0]
        self.assertFalse(held.source_supported_example)
        with self.assertRaisesRegex(ValueError, "four slots"):
            validate_working_capital(panel, values, current, evidence.iloc[:3], historical)

    def test_input_order_does_not_change_results_or_provenance(self):
        panel, fields, quality = synthetic_panel()
        aligned = align_inputs(panel, fields)
        replay = align_inputs(panel, fields.sample(frac=1, random_state=17))
        left, checks, provenance = evaluate_base(panel, aligned, quality)
        right, replay_checks, replay_provenance = evaluate_base(panel, replay, quality)
        pd.testing.assert_frame_equal(left, right)
        pd.testing.assert_frame_equal(checks, replay_checks)
        pd.testing.assert_frame_equal(provenance, replay_provenance)


class CorrectionTests(unittest.TestCase):
    def test_versioned_selection_is_idempotent(self):
        self.assertEqual(select_correction(10., 10., 40.), (40., "applied"))
        self.assertEqual(select_correction(40., 10., 40.), (40., "already_applied"))
        with self.assertRaisesRegex(ValueError, "original edition"):
            select_correction(20., 10., 40.)
        with self.assertRaisesRegex(ValueError, "finite"):
            select_correction(np.nan, 10., 40.)

    def test_c3_requires_matching_issuer_year_basis_and_edition(self):
        cells = pd.DataFrame([dict(symbol="TEST", basis="standalone", fy_end_year=2024,
                                   field=R, selected_value=10., correction_id="", version="0A.1",
                                   action="", evidence_key="", evidence_url="", evidence_page="",
                                   source_edition="", reason="")])
        ledger = pd.DataFrame([dict(id="TEST_2024", symbol="TEST", fy=2024, field=R, basis="standalone",
                                    edition="own", result="confirmed extraction error", version="C3_TR_v1",
                                    key="filing", normalized_crore=40., F1_or_0C1_crore=10.,
                                    page=6, explanation="Current bucket")])
        manifest = pd.DataFrame([dict(key="filing", symbol="TEST", fiscal_year=2024,
                                      basis="standalone", url="https://example.invalid/report")])
        revised, events = apply_receivables_corrections(cells, ledger, manifest)
        self.assertEqual(cells.selected_value.iloc[0], 10.)
        self.assertEqual(revised.selected_value.iloc[0], 40.)
        self.assertEqual(events.action.iloc[0], "applied")
        again, events2 = apply_receivables_corrections(revised, ledger, manifest)
        self.assertEqual(again.selected_value.iloc[0], 40.)
        self.assertEqual(events2.action.iloc[0], "already_applied")
        with self.assertRaisesRegex(ValueError, "incompatible"):
            apply_receivables_corrections(cells, ledger, manifest.assign(fiscal_year=2025))
        with self.assertRaisesRegex(ValueError, "Unapproved"):
            apply_receivables_corrections(cells, ledger.assign(edition="comparative"), manifest)


if __name__ == "__main__":
    unittest.main()
