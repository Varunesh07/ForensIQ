"""Observation-level comparisons against the frozen financial research."""
import numpy as np
import pandas as pd

from ..data_catalog import CORE, FEATURES
from .inputs import RTOL, ATOL, KEY, validate_keys


def _aligned(actual, expected, label):
    if not actual.index.is_unique or not expected.index.is_unique:
        raise ValueError(f"{label}: duplicate comparison keys")
    if set(actual.index) != set(expected.index):
        raise ValueError(f"{label}: observation identifier sets differ")
    return actual.sort_index(), expected.reindex(actual.sort_index().index)


def numeric_report(actual, expected, label, columns):
    """Report exact ID-aligned coverage, agreement and representative mismatches."""
    actual, expected = _aligned(actual, expected, label)
    rows = []
    for column in columns:
        left = actual[column].to_numpy(dtype=float, na_value=np.nan)
        right = expected[column].to_numpy(dtype=float, na_value=np.nan)
        comparable = ~np.isnan(left) & ~np.isnan(right)
        matched = comparable & np.isclose(left, right, rtol=RTOL, atol=ATOL)
        missing_disagreement = np.isnan(left) != np.isnan(right)
        mismatch = comparable & ~matched
        failures = mismatch | missing_disagreement
        differences = np.abs(left[comparable] - right[comparable])
        examples = [f"{actual.index[i]}: calculated={left[i]!r}, archived={right[i]!r}"
                    for i in np.flatnonzero(failures)[:5]]
        rows.append({
            "comparison": label, "feature": column, "comparable": int(comparable.sum()),
            "matching": int(matched.sum()), "mismatches": int(mismatch.sum()),
            "max_abs_difference": float(differences.max()) if len(differences) else None,
            "missing_value_disagreements": int(missing_disagreement.sum()),
            "representative_mismatches": " | ".join(examples),
            "resolution": "requires review" if failures.any() else "matched within tolerance",
        })
    return pd.DataFrame(rows)


def categorical_report(actual, expected, label, columns):
    actual, expected = _aligned(actual, expected, label)
    rows = []
    for column in columns:
        left, right = actual[column], expected[column]
        comparable = left.notna() & right.notna()
        same = left.eq(right).fillna(False)
        matched = comparable & same
        mismatch = comparable & ~same
        missing = left.isna().ne(right.isna())
        failed = mismatch | missing
        examples = [f"{key}: calculated={left.loc[key]!r}, archived={right.loc[key]!r}"
                    for key in failed[failed].index[:5]]
        rows.append({"comparison": label, "feature": column, "comparable": int(comparable.sum()),
                     "matching": int(matched.sum()), "mismatches": int(mismatch.sum()),
                     "max_abs_difference": None, "missing_value_disagreements": int(missing.sum()),
                     "representative_mismatches": " | ".join(examples),
                     "resolution": "requires review" if failed.any() else "matched exactly"})
    return pd.DataFrame(rows)


def compare_research(tables, panel, cells, base, final, checks, masks, working, changes):
    """Reproduce 0C.1/0C.2, C3 arithmetic and eligibility with independent inputs."""
    metadata = ["symbol", "basis", "fy_end_year", "industry"]
    reports = []
    for name in ("f1", "extended", "extended_c3"):
        archived = tables[name].set_index("id")
        reports.append(categorical_report(panel, archived, name + "_metadata", metadata))
    reports.extend([
        numeric_report(base, tables["extended"].set_index("id"), "archived_extended_PAT_v1", FEATURES),
        numeric_report(final, tables["extended_c3"].set_index("id"), "archived_extended_C3_TR_v1", FEATURES),
        numeric_report(final, tables["f1"].set_index("id"), "archived_core_F1", CORE),
        categorical_report(masks, tables["eligibility"].set_index("id"), "archived_feature_eligibility", FEATURES),
    ])
    # Independently verify the reconstructed 0C.1 quality decisions and inputs.
    prior_checks = tables["base_checks"].set_index(["id", "feature"])
    calculated_checks = checks.set_index(["id", "feature"]).drop(columns="value").rename(
        columns={"base_value": "value", "base_reason": "reason"})
    reports.append(numeric_report(calculated_checks, prior_checks, "0C1_feature_check_values", ["value"]))
    reports.append(categorical_report(calculated_checks, prior_checks, "0C1_feature_check_flags",
        ["reason", "input_future", "small_base", "scope_review", "pat_override", "all_inputs_supported"]))
    archived_cells = tables["base_cells"].rename(columns={"year": "fy_end_year", "later": "future"})
    archived_cells = archived_cells.loc[archived_cells.field.isin(cells.field.unique())].copy()
    archived_cells["basis"] = "standalone"
    keys = KEY + ["field"]
    validate_keys(archived_cells, keys, "0C1 archived selected inputs")
    archived_cells = archived_cells.set_index(keys)
    validate_keys(cells, keys, "reconstructed source cells")
    selected_cells = cells.set_index(keys)
    if not set(archived_cells.index) <= set(selected_cells.index):
        raise ValueError("Archived financial input references are missing")
    selected_cells = selected_cells.reindex(archived_cells.index)
    reports.append(numeric_report(selected_cells, archived_cells, "0C1_source_amounts", ["phase0a1_value"]))
    reports.append(categorical_report(selected_cells, archived_cells, "0C1_source_flags",
        ["higher", "future", "verified", "corrected"]))

    wc = working.set_index(["id", "feature"])
    archived_wc = tables["working_capital"].set_index(["id", "feature"])
    reports.append(numeric_report(wc, archived_wc, "C3_working_capital_evidence", ["source_gap"]))
    reports.append(categorical_report(wc, archived_wc, "C3_working_capital_flags",
                                      ["key", "small", "same_edition_match", "source_supported_example"]))
    change_index = changes.set_index(["id", "feature"])
    archived_changes = tables["sensitivity"].set_index(["id", "feature"])
    reports.append(numeric_report(change_index, archived_changes, "C3_corrected_feature_sensitivity", ["before", "after"]))
    return pd.concat(reports, ignore_index=True)


def summarize_coverage(panel, base, final, masks, classification):
    validate_keys(classification, ["feature"], "final feature classification")
    reference = classification.set_index("feature")
    result = []
    for feature in FEATURES:
        before, current, eligible = base[feature].notna(), final[feature].notna(), masks[feature]
        archived = reference.loc[feature]
        row = {
            "feature": feature, "role": archived.role, "base_calculable": int(before.sum()),
            "calculable": int(current.sum()), "calculable_companies": int(panel.loc[current, "symbol"].nunique()),
            "missing": int((~current).sum()), "eligible": int(eligible.sum()),
            "eligible_companies": int(panel.loc[eligible, "symbol"].nunique()),
        }
        if (row["base_calculable"] != archived.available or row["calculable"] != archived.candidate_available
                or row["eligible"] != archived.eligible or row["eligible_companies"] != archived.eligible_companies):
            row["classification_match"] = False
        else:
            row["classification_match"] = True
        result.append(row)
    return pd.DataFrame(result)


def validation_summary(counts, panel, masks, coverage, report, events):
    core = masks[list(CORE)].all(axis=1)
    both = masks.tr_gap & masks.stock_gap
    population = {
        **{k: int(v) for k, v in counts.items()},
        "extended_observations": len(panel), "extended_companies": int(panel.symbol.nunique()),
        "core_eligible_observations": int(core.sum()),
        "core_eligible_companies": int(panel.loc[core, "symbol"].nunique()),
        "receivables_gap_eligible": int(masks.tr_gap.sum()),
        "inventory_gap_eligible": int(masks.stock_gap.sum()),
        "both_gaps_eligible": int(both.sum()), "both_gaps_and_core": int((both & core).sum()),
        "first_fy": int(panel.fy_end_year.min()), "last_fy": int(panel.fy_end_year.max()),
        "reporting_basis": sorted(panel.basis.unique().tolist()),
    }
    expected = dict(statement_records=28060, original_companies=1270, financial_values=1220350,
                    field_quality_records=392840, extended_observations=1082, extended_companies=335,
                    core_eligible_observations=1029, core_eligible_companies=325,
                    receivables_gap_eligible=9, inventory_gap_eligible=12,
                    both_gaps_eligible=6, both_gaps_and_core=5)
    count_differences = {k: {"expected": v, "actual": population[k]}
                         for k, v in expected.items() if population[k] != v}
    discrepancies = int(report.mismatches.sum() + report.missing_value_disagreements.sum())
    result = {"dataset_version": "phase_1b_C3_TR_v1", "population": population,
              "relative_tolerance": RTOL, "absolute_tolerance": ATOL,
              "compared_fields": len(report), "discrepancies": discrepancies,
              "classification_disagreements": int((~coverage.classification_match).sum()),
              "count_disagreements": count_differences,
              "corrections_by_version": {str(k): int(v) for k, v in events.version.value_counts().items()},
              "status": "passed" if not count_differences and not discrepancies and coverage.classification_match.all()
                        else "failed",
              "population_limitation": "Frozen provisional standalone research population; targeted source evidence only."}
    return result
