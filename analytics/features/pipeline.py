"""Reproducible Phase 1B private analytical datasets for Phase 1C consumption."""
import argparse
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import duckdb
import pandas as pd

from ..config import project_root
from ..data_catalog import CATALOG, CORE, FEATURES
from .eligibility import (
    evaluate_base, select_c3_values, validate_working_capital, apply_eligibility,
    eligibility_matrix, build_provenance,
)
from .inputs import FEATURE_INPUTS, load_inputs, prepare_base, apply_receivables_corrections, align_inputs, amount_matrices
from .registry import build_registry
from .validation import compare_research, summarize_coverage, validation_summary

VERSION = "phase_1b_C3_TR_v1"


@dataclass
class PipelineResult:
    extended: pd.DataFrame
    core: pd.DataFrame
    eligibility: pd.DataFrame
    provenance: pd.DataFrame
    corrections: pd.DataFrame
    correction_changes: pd.DataFrame
    working_capital: pd.DataFrame
    registry: pd.DataFrame
    coverage: pd.DataFrame
    discrepancies: pd.DataFrame
    summary: dict
    input_manifest: pd.DataFrame


def input_manifest(root):
    items = [(name, spec.path, spec.version) for name, spec in CATALOG.items()]
    items += [(name, path, "archived research") for name, path in FEATURE_INPUTS.items()]
    rows = []
    for name, relative, version in sorted(items):
        with (root / relative).open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        rows.append({"input": name, "relative_path": relative, "version": version, "sha256": digest})
    return pd.DataFrame(rows)


def _application_datasets(panel, values, eligibility, masks, correction_events):
    metadata = panel[["id", "symbol", "company_name", "fy_end_year", "basis", "industry",
                      "status", "review_scope", "later", "phase0b_pat_change"]].copy()
    core_mask = masks.reindex(panel.index)[list(CORE)].all(axis=1)
    core_checks = eligibility.loc[eligibility.feature.isin(CORE)]
    core_review = core_checks.groupby("id").manual_review_required.any().reindex(panel.index)
    core_support = core_checks.groupby("id").all_inputs_supported.all().reindex(panel.index)
    metadata["core_eligible"] = core_mask
    metadata["core_manual_review_required"] = core_review
    metadata["core_source_inputs_supported"] = core_support
    metadata["core_quality_status"] = core_mask.map({True: "provisional_core_eligible", False: "withheld_core_review"})
    metadata["receivables_gap_eligible"] = masks.tr_gap.reindex(panel.index)
    metadata["inventory_gap_eligible"] = masks.stock_gap.reindex(panel.index)
    metadata["both_working_capital_gaps_eligible"] = metadata.receivables_gap_eligible & metadata.inventory_gap_eligible
    c3_ids = set(correction_events.loc[correction_events.version.eq("C3_TR_v1"), "symbol"] + "_" +
                 correction_events.loc[correction_events.version.eq("C3_TR_v1"), "fy_end_year"].astype(str))
    metadata["TR_override"] = metadata.id.isin(c3_ids)
    metadata["dataset_version"] = VERSION
    extended = metadata.join(values[list(FEATURES)]).reset_index(drop=True)
    core = metadata.loc[core_mask].join(values[list(CORE)]).reset_index(drop=True)
    return extended, core


def build(root=None) -> PipelineResult:
    """Build Phase 1B entirely from the preserved financial inputs and frozen policies."""
    root = project_root(root)
    inputs = load_inputs(root)
    t = inputs.tables
    registry = build_registry(t["classification"], t["unsupported"])
    panel, cells, base_events = prepare_base(t)
    aligned = align_inputs(panel, cells)
    base, checks, base_provenance = evaluate_base(panel, aligned, t["prior_quality"])
    corrected, c3_events = apply_receivables_corrections(cells, t["ledger_c3"], t["evidence_c3"])
    corrected_aligned = align_inputs(panel, corrected)
    final, checks, changes = select_c3_values(panel, base, checks, corrected_aligned,
                                              c3_events, t["sensitivity"])
    current, _ = amount_matrices(aligned, panel.index)
    wc = validate_working_capital(panel, base, current, t["comparisons_c3"], t["working_capital"])
    c3_hold = set(c3_events.symbol + "_" + c3_events.fy_end_year.astype(str))
    eligibility = apply_eligibility(panel, checks, wc, c3_hold)
    masks = eligibility_matrix(eligibility)
    corrections = pd.concat([base_events, c3_events], ignore_index=True).sort_values(
        ["symbol", "basis", "fy_end_year", "field", "version"]).reset_index(drop=True)
    provenance = build_provenance(base_provenance, corrected_aligned, eligibility)
    extended, core = _application_datasets(panel, final, eligibility, masks, corrections)
    coverage = summarize_coverage(panel, base, final, masks, t["classification"])
    report = compare_research(t, panel, cells, base, final, checks, masks, wc, changes)
    summary = validation_summary(inputs.counts, panel, masks, coverage, report, corrections)
    summary["correction_feature_changes"] = len(changes)
    summary["provenance_input_references"] = len(provenance)
    return PipelineResult(extended, core, eligibility, provenance, corrections, changes, wc,
                          registry, coverage, report, summary, input_manifest(root))


def _output_path(root, output):
    target = Path(output).resolve() if output is not None else root / "analytics" / "phase_1b"
    repository = Path(__file__).resolve().parents[2]
    if target.is_relative_to(repository) and not target.is_relative_to(repository / ".local-data"):
        raise ValueError("Private feature outputs inside the repository must remain under .local-data")
    return target


def generate(root=None, output=None):
    """Validate the archived replay and export only to an authorized local location."""
    root = project_root(root)
    target = _output_path(root, output)
    result = build(root)
    target.mkdir(parents=True, exist_ok=True)
    result.discrepancies.to_csv(target / "discrepancy_report.csv", index=False, lineterminator="\n")
    (target / "validation_summary.json").write_text(json.dumps(result.summary, indent=2, allow_nan=False) + "\n",
                                                     encoding="utf-8")
    if result.summary["status"] != "passed":
        raise ValueError(f"Historical validation failed; inspect {target / 'discrepancy_report.csv'}")
    datasets = {
        "extended_financial_features": result.extended,
        "core_financial_features": result.core,
        "feature_eligibility": result.eligibility,
        "feature_provenance": result.provenance,
    }
    with duckdb.connect() as db:
        for name, frame in datasets.items():
            db.from_df(frame).write_parquet(str(target / (name + ".parquet")))
    summaries = {
        "correction_application": result.corrections,
        "correction_feature_changes": result.correction_changes,
        "working_capital_evidence": result.working_capital,
        "feature_registry": result.registry,
        "feature_coverage": result.coverage,
        "input_manifest": result.input_manifest,
    }
    for name, frame in summaries.items():
        frame.to_csv(target / (name + ".csv"), index=False, lineterminator="\n")
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    print(generate(args.root, args.output))


if __name__ == "__main__":
    main()
