"""Source eligibility and frozen Phase 0C.3 evidence gates."""
import numpy as np
import pandas as pd

from ..data_catalog import CORE, FEATURES
from .calculations import calculate_extended
from .inputs import amount_matrices, validate_keys, near
from .registry import (
    DEFINITIONS, DIRECT_FIELD_FEATURES, RECEIVABLES_HOLD, WORKING_CAPITAL,
    S, P, A, R, I,
)

# Recorded across-observation holds in Phase 0C.3 finance.py, including scope,
# comparative and restatement conflicts that require source review.
EDITION_HOLDS = frozenset({"ITC_2025", "DBREALTY_2024", "NETWEB_2026", "TECHM_2025", "SUVEN_2025"})


def _feature_inputs(aligned, name):
    definition = DEFINITIONS[name]
    return aligned.loc[
        (aligned.offset.eq(0) & aligned.field.isin(definition.current))
        | (aligned.offset.eq(1) & aligned.field.isin(definition.prior))
    ].copy()


def evaluate_base(panel, aligned, prior_quality):
    """Recompute the 0C.1 PAT_v1 candidates and historical quality flags."""
    validate_keys(prior_quality, ["id", "feature"], "inherited feature gates")
    legacy = prior_quality.set_index(["id", "feature"]).higher
    ids = panel.index
    current, prior = amount_matrices(aligned, ids)
    arithmetic = calculate_extended(current, prior)
    values = pd.DataFrame(index=ids)
    checks = []
    provenance = []
    for name in FEATURES:
        inputs = _feature_inputs(aligned, name)
        grouped = inputs.groupby("id", sort=False)
        expected = len(DEFINITIONS[name].current) + len(DEFINITIONS[name].prior)
        if not grouped.size().reindex(ids).eq(expected).all():
            raise ValueError(f"{name}: incomplete input reference contract")

        def any_flag(column):
            return grouped[column].any().reindex(ids).astype(bool)

        inputs["missing_input"] = inputs.phase0a1_value.isna() | inputs.selected_value.isna()
        inputs["bad_field"] = ~inputs.higher.fillna(False).astype(bool)
        inputs["invalid_period"] = ~inputs.period_valid
        inputs["unverified_zero"] = inputs.selected_value.eq(0) & ~inputs.direct_supported.fillna(False).astype(bool)
        inputs["future_flag"] = inputs.future.fillna(False).astype(bool)
        inputs["supported"] = inputs.direct_supported.fillna(False).astype(bool)
        grouped = inputs.groupby("id", sort=False)
        reason = pd.Series("available", index=ids, dtype="string")

        def exclude(mask, label):
            reason.loc[reason.eq("available") & mask] = label

        exclude(any_flag("missing_input"), "missing_input")
        exclude(any_flag("invalid_period"), "invalid_period")
        exclude(any_flag("bad_field"), "field_quality")
        math_reason = arithmetic.reason[name]
        for label in ("capex_sign", "finance_cost_sign", "nonpositive_equity"):
            exclude(math_reason.eq(label), label)
        if name in ("tr_gap", "stock_gap"):
            field = R if name == "tr_gap" else I
            exclude(prior[field].le(0), "nonpositive_base")
        prior_gate = pd.Series(True, index=ids)
        if name not in DIRECT_FIELD_FEATURES:
            keys = pd.MultiIndex.from_arrays([ids, [name] * len(ids)], names=["id", "feature"])
            selected = legacy.reindex(keys)
            if selected.isna().any():
                raise ValueError(f"{name}: missing inherited feature gate")
            prior_gate = pd.Series(selected.to_numpy(dtype=bool), index=ids)
            if name == "cash_conversion":
                prior_gate |= panel.phase0b_pat_change
            exclude(~prior_gate, "prior_feature_gate")
        for label in ("nonpositive_base", "missing_input"):
            exclude(math_reason.eq(label), label)
        candidate = arithmetic.values[name].where(reason.eq("available"))
        if (candidate.notna() != reason.eq("available")).any():
            raise ValueError(f"{name}: arithmetic reason and candidate disagree")
        values[name] = candidate
        flag = pd.DataFrame({
            "id": ids, "feature": name, "base_value": candidate,
            "base_reason": reason, "base_calculable": candidate.notna(),
            "input_future": any_flag("future_flag"),
            "small_base": arithmetic.small_base[name] & candidate.notna(),
            "scope_review": panel.review_scope.astype(bool),
            "prior_feature_gate": prior_gate,
            "invalid_period": any_flag("invalid_period"),
            "field_quality_restricted": any_flag("bad_field"),
            "unverified_zero": any_flag("unverified_zero"),
            "all_inputs_supported": grouped.supported.all().reindex(ids) & candidate.notna(),
            "pat_override": panel.phase0b_pat_change.astype(bool) & (P in DEFINITIONS[name].current),
        }, index=ids).reset_index(drop=True)
        checks.append(flag)
        inputs["feature"] = name
        provenance.append(inputs)
    return values, pd.concat(checks, ignore_index=True), pd.concat(provenance, ignore_index=True)


def select_c3_values(panel, base_values, checks, corrected_aligned, correction_events, sensitivity):
    """Recalculate only the seven historically revised features from corrected amounts."""
    validate_keys(sensitivity, ["id", "feature"], "C3 sensitivity")
    ids_by_key = {(r.symbol, r.basis, r.fy_end_year): r.id for r in panel.itertuples()}
    corrected_keys = {(r.symbol, r.basis, r.fy_end_year) for r in correction_events.itertuples()}
    expected = set()
    for symbol, basis, year in corrected_keys:
        observation = ids_by_key[(symbol, basis, year)]
        expected.update((observation, feature) for feature in ("receivable_days", "receivables_assets"))
        if (symbol, basis, year - 1) in corrected_keys:
            expected.update((observation, feature) for feature in ("receivables_growth", "tr_gap", "days_change"))
    if expected != set(zip(sensitivity.id, sensitivity.feature)):
        raise ValueError("C3 recomputation scope differs from the authorized correction sensitivity")
    current, prior = amount_matrices(corrected_aligned, panel.index)
    calculated = calculate_extended(current, prior)
    final = base_values.copy()
    recalculations = []
    for observation, name in sorted(expected):
        value = calculated.values.loc[observation, name]
        if pd.isna(value):
            raise ValueError(f"{observation}/{name}: C3 corrected arithmetic is unavailable")
        before = base_values.loc[observation, name]
        final.loc[observation, name] = value
        recalculations.append({"id": observation, "feature": name, "before": before,
                               "after": value, "small_base_after": bool(calculated.small_base.loc[observation, name])})
    changes = pd.DataFrame(recalculations)
    checks = checks.merge(changes[["id", "feature", "small_base_after"]].assign(c3_recalculated=True),
                          on=["id", "feature"], how="left", validate="one_to_one")
    checks["c3_recalculated"] = checks.c3_recalculated.fillna(False).astype(bool)
    checks["final_small_base"] = checks.small_base_after.where(checks.c3_recalculated, checks.small_base).astype(bool)
    checks = checks.drop(columns="small_base_after")
    values_long = final.rename_axis("id").reset_index().melt(id_vars="id", var_name="feature", value_name="value")
    checks = checks.merge(values_long, on=["id", "feature"], validate="one_to_one")
    checks["calculable"] = checks.value.notna()
    checks["calculation_reason"] = checks.base_reason.where(~checks.c3_recalculated, "C3 corrected arithmetic")
    return final, checks, changes


def validate_working_capital(panel, base_values, current, comparisons, historical):
    """Reconstruct strict four-input evidence gates from archived common-edition pairs."""
    validate_keys(historical, ["id", "feature"], "primary working-capital evidence pairs")
    results = []
    for row in historical.itertuples():
        if row.id not in panel.index or row.feature not in ("tr_gap", "stock_gap"):
            raise ValueError("Unexpected working-capital evidence observation")
        field, slot, prior_slot = (R, "receivables", "prior_receivables") if row.feature == "tr_gap" else (I, "inventory", "prior_inventory")
        expected = {"sales": (S, 0), "prev_sales": (S, 1), slot: (field, 0), prior_slot: (field, 1)}
        observation = panel.loc[row.id]
        selected = comparisons.loc[
            comparisons.id.eq(row.id) & comparisons.key.eq(row.key) & comparisons.slot.isin(expected)
        ]
        if len(selected) != 4 or selected.slot.nunique() != 4:
            raise ValueError(f"{row.id}/{row.feature}: common-edition evidence must contain exactly four slots")
        for line in selected.itertuples():
            required, offset = expected[line.slot]
            if (line.field != required or line.fy != observation.fy_end_year - offset
                    or line.symbol != observation.symbol or line.basis != observation.basis):
                raise ValueError(f"{row.id}/{row.feature}: source evidence has an incompatible financial key")
        amounts = selected.set_index("slot").normalized_crore
        prior_sales, prior_amount = amounts["prev_sales"], amounts[prior_slot]
        if pd.isna(amounts).any() or min(prior_sales, prior_amount) <= 0:
            raise ValueError(f"{row.id}/{row.feature}: evidence contains an invalid denominator")
        source_gap = amounts[slot] / prior_amount - amounts["sales"] / prior_sales
        small = min(prior_sales, prior_amount) < 0.001 * current.loc[row.id, A]
        matched = selected.result.eq("confirmed match").all()
        supported = (matched and not small and row.id not in EDITION_HOLDS
                     and not observation.review_scope and pd.notna(base_values.loc[row.id, row.feature]))
        results.append({"id": row.id, "feature": row.feature, "key": row.key,
                        "source_gap": source_gap, "small": bool(small),
                        "same_edition_match": bool(matched), "source_supported_example": bool(supported)})
    return pd.DataFrame(results)


def apply_eligibility(panel, checks, working_capital, c3_hold_ids):
    """Apply Phase 0C.3 availability, scope, edition, denominator and evidence policies."""
    result = checks.copy()
    result["role"] = result.feature.map({name: d.role for name, d in DEFINITIONS.items()})
    result["basis_valid"] = result.id.map(panel.basis).eq("standalone")
    result["edition_hold"] = result.id.isin(EDITION_HOLDS)
    result["c3_trade_hold"] = result.id.isin(c3_hold_ids) & result.feature.isin(RECEIVABLES_HOLD)
    result["required_gap"] = result.feature.map(WORKING_CAPITAL)
    result = result.merge(
        working_capital[["id", "feature", "source_supported_example"]].rename(columns={"feature": "required_gap"}),
        on=["id", "required_gap"], how="left", validate="many_to_one")
    result["working_capital_gate"] = result.required_gap.isna() | result.source_supported_example.fillna(False).astype(bool)
    result = result.drop(columns=["source_supported_example"])
    result["eligible"] = (
        result.base_calculable & result.calculable & result.basis_valid
        & ~result.input_future & ~result.scope_review & ~result.small_base
        & ~result.edition_hold & ~result.c3_trade_hold & result.working_capital_gate
    )
    state_by_role = {"core": "core_screening_eligible", "specialized": "specialized_eligible",
                     "descriptive": "descriptive_only", "exploratory": "exploratory_only"}
    result["eligibility_state"] = np.where(result.eligible, result.role.map(state_by_role),
                                            np.where(result.calculable, "withheld", "unavailable"))
    flags = {
        "input_future": "later_input", "scope_review": "scope_review",
        "small_base": "small_denominator", "edition_hold": "edition_conflict",
        "c3_trade_hold": "C3_receivables_review", "invalid_period": "invalid_period",
        "field_quality_restricted": "field_quality", "unverified_zero": "reported_zero_review",
    }
    reasons = []
    for row in result.itertuples():
        conditions = [label for col, label in flags.items() if getattr(row, col)]
        if not row.basis_valid:
            conditions.append("reporting_basis")
        if not row.working_capital_gate:
            conditions.append("working_capital_evidence")
        if not row.calculable:
            conditions.append(row.base_reason)
        reasons.append("|".join(dict.fromkeys(conditions)))
    result["review_reasons"] = reasons
    result["manual_review_required"] = result.review_reasons.ne("")
    result["quality_status"] = np.where(result.eligible, "provisional_eligible",
                                         np.where(result.calculable, "withheld_review", "unavailable_review"))
    return result.sort_values(["id", "feature"]).reset_index(drop=True)


def eligibility_matrix(eligibility):
    validate_keys(eligibility, ["id", "feature"], "feature eligibility")
    return eligibility.pivot(index="id", columns="feature", values="eligible")[list(FEATURES)].sort_index()


def build_provenance(base_inputs, corrected_aligned, eligibility):
    """Keep exact input selection, latest version, source flags and gated use per feature."""
    columns = ["selected_value", "calculation_value", "correction_id", "version", "action",
               "evidence_key", "evidence_url", "evidence_page", "source_edition", "reason"]
    latest = corrected_aligned[["id", "offset", "field", *columns]].rename(
        columns={c: f"latest_{c}" for c in columns})
    result = base_inputs.merge(latest, on=["id", "offset", "field"], validate="many_to_one")
    selected = eligibility[["id", "feature", "c3_recalculated", "calculable", "eligible",
                            "eligibility_state", "review_reasons"]]
    result = result.merge(selected, on=["id", "feature"], validate="many_to_one")
    for column in columns:
        result["base_" + column] = result[column]
        result[column] = result[column].where(~result.c3_recalculated, result["latest_" + column])
    result["used_for_calculation"] = result.calculable
    return result.sort_values(["id", "feature", "offset", "field"]).reset_index(drop=True)
