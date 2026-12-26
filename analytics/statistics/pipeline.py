"""Phase 1C.1 offline statistical scoring on the private Phase 1B outputs."""
import argparse
import hashlib
import json
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from ..config import project_root
from ..data_catalog import CORE, dataset_path
from .historical import historical_indicators
from .replay import ARCHIVE, historical_replay, historical_indicator_replay
from .scoring import VERSION, select_reference, score_reference, rank_candidates, validate_observations

REFERENCE_ID = "phase_1b_core_standalone_FY2018_2022"
INPUTS = ("core_financial_features", "extended_financial_features", "feature_eligibility", "feature_provenance")


def load_feature_outputs(root):
    folder = root / "analytics" / "phase_1b"
    summary = json.loads((folder / "validation_summary.json").read_text(encoding="utf-8"))
    if summary["status"] != "passed" or summary["discrepancies"] != 0:
        raise ValueError("Validated Phase 1B outputs are required")
    with duckdb.connect() as db:
        tables = {name: db.read_parquet(str(folder / (name + ".parquet"))).df() for name in INPUTS}
    core, extended, eligibility, provenance = (tables[name] for name in INPUTS)
    validate_observations(core)
    validate_observations(extended)
    if eligibility.duplicated(["id", "feature"]).any():
        raise ValueError("Duplicate Phase 1B eligibility keys")
    if (len(extended), extended.symbol.nunique(), len(core), core.symbol.nunique()) != (1082, 335, 1029, 325):
        raise ValueError("Unexpected frozen Phase 1B population")
    matrix = eligibility.loc[eligibility.feature.isin(CORE)].pivot(index="id", columns="feature", values="eligible")
    if set(matrix.index) != set(extended.id) or set(matrix.columns) != set(CORE) or matrix.isna().any().any():
        raise ValueError("Incomplete eligibility matrix")
    approved = matrix[list(CORE)].all(axis=1)
    if set(approved.index[approved]) != set(core.id):
        raise ValueError("Core screening membership differs from feature gates")
    if not extended.set_index("id").core_eligible.reindex(approved.index).eq(approved).all():
        raise ValueError("Extended dataset membership flags differ from the eligibility matrix")
    expected = extended.set_index("id").loc[core.id]
    if not np.array_equal(expected[list(CORE)].to_numpy(), core[list(CORE)].to_numpy()) or not expected.core_eligible.all():
        raise ValueError("Core and extended feature values or membership disagree")
    keys = ["symbol", "basis", "fy_end_year", "industry"]
    if not expected[keys].reset_index(drop=True).equals(core[keys].reset_index(drop=True)):
        raise ValueError("Core and extended company, period or industry metadata disagree")
    if not core.dataset_version.eq(summary["dataset_version"]).all() or not extended.dataset_version.eq(summary["dataset_version"]).all():
        raise ValueError("Mixed feature dataset versions")
    return core, extended, eligibility, provenance, summary


def _combined_text(values):
    result = set()
    for v in values.dropna():
        result.update(x for x in str(v).split("|") if x)
    return "|".join(sorted(result))


def quality_queue(extended, eligibility, provenance, train, scored):
    """Separate quality flags from score values; keep missing inputs and evidence."""
    core_gate = eligibility.loc[eligibility.feature.isin(CORE)].copy()
    review_columns = ["correction_id", "latest_correction_id", "evidence_key", "latest_evidence_key",
                      "evidence_url", "c3_evidence_keys", "c3_evidence_results"]
    core_source = provenance.loc[provenance.feature.isin(CORE)].copy()
    field_key = core_source.field.astype(str) + "@" + core_source.input_year.astype(str)
    for flag, name in (("missing_input", "missing_source_fields"), ("bad_field", "restricted_source_fields"),
                       ("invalid_period", "invalid_period_fields"), ("unverified_zero", "unverified_zero_fields")):
        core_source[name] = field_key.where(core_source[flag].fillna(False), "")
        review_columns.append(name)
    source = core_source.groupby(["id", "feature"])[review_columns].agg(_combined_text).reset_index()
    details = core_gate.merge(source, on=["id", "feature"], validate="one_to_one")
    if len(details) != len(core_gate):
        raise ValueError("Missing core input provenance")
    withheld = extended.loc[~extended.core_eligible | ~extended.id.isin(set(train.id) | set(scored.id)),
                            ["id", "symbol", "fy_end_year", "basis", "industry", "status", "review_scope",
                             "later", "core_eligible", "core_quality_status", "phase0b_pat_change", "TR_override"]].copy()
    withheld["withholding_reason"] = np.where(withheld.core_eligible, "nonfinite_core_or_reference_unavailable", "core_quality_gate")
    flagged = details.loc[details.id.isin(withheld.id)].copy()
    missing = flagged.loc[~flagged.calculable | ~np.isfinite(flagged.value)].groupby("id").feature.agg(_combined_text)
    blocked = flagged.loc[~flagged.eligible].groupby("id").feature.agg(_combined_text)
    reasons = flagged.groupby("id").review_reasons.agg(_combined_text)
    withheld["missing_or_nonfinite_features"] = withheld.id.map(missing).astype("string").fillna("")
    withheld["withheld_features"] = withheld.id.map(blocked).fillna("")
    withheld["review_reasons"] = withheld.id.map(reasons).fillna("")
    for c in review_columns:
        withheld[c] = withheld.id.map(flagged.groupby("id")[c].agg(_combined_text)).fillna("")
    return withheld.sort_values("id"), flagged.sort_values(["id", "feature"]), details


def input_fingerprints(root):
    paths = [root / "analytics" / "phase_1b" / (name + ".parquet") for name in INPUTS]
    paths += [root / "analytics/phase_1b/validation_summary.json", *(root / p for p in ARCHIVE.values()),
              dataset_path("f1", root), dataset_path("pat_matrix", root), dataset_path("extended", root)]
    rows=[]
    for p in paths:
        with p.open("rb") as stream:
            rows.append({"path":p.relative_to(root).as_posix(),"sha256":hashlib.file_digest(stream,"sha256").hexdigest()})
    return pd.DataFrame(rows)


def generate(root=None, output=None):
    root = project_root(root)
    target = Path(output).resolve() if output else root / "analytics" / "phase_1c1"
    repo = Path(__file__).resolve().parents[2]
    if target.is_relative_to(repo) and not target.is_relative_to(repo / ".local-data"):
        raise ValueError("Private statistical outputs must remain under .local-data")
    core, extended, eligibility, provenance, feature_summary = load_feature_outputs(root)
    train, candidates = select_reference(core)
    scores, detail = score_reference(train, candidates, reference_id=REFERENCE_ID)
    scored = scores.loc[np.isfinite(scores.Tail)].copy()
    scores = scores.merge(core[["id","company_name","dataset_version","core_quality_status","core_manual_review_required",
                                "core_source_inputs_supported","receivables_gap_eligible","inventory_gap_eligible",
                                "both_working_capital_gaps_eligible"]],
                          on="id",validate="one_to_one")
    withheld, withheld_features, source_details = quality_queue(extended,eligibility,provenance,train,scored)
    detail = detail.merge(source_details[["id","feature","eligible","quality_status","manual_review_required","review_reasons",
                  "all_inputs_supported","scope_review","input_future","small_base","field_quality_restricted","unverified_zero",
                  "correction_id","latest_correction_id","evidence_key","latest_evidence_key","evidence_url",
                  "c3_evidence_keys","c3_evidence_results","missing_source_fields","restricted_source_fields",
                  "invalid_period_fields","unverified_zero_fields"]],on=["id","feature"],validate="one_to_one")
    detail["reference_first_year"]=int(train.fy_end_year.min())
    detail["reference_last_year"]=int(train.fy_end_year.max())
    detail["scoring_version"]=VERSION
    detail["dataset_version"]=feature_summary["dataset_version"]
    history=historical_indicators(extended,eligibility,scored)
    ranked=rank_candidates(scores).merge(history.drop(columns=["symbol","basis","fy_end_year","core_eligible"]),
                                          on="id",validate="one_to_one")
    history_columns=[c for c in history.columns if c not in ("id","symbol","basis","fy_end_year","core_eligible","history_status")]
    history_coverage={c:int(history[c].notna().sum()) for c in history_columns}
    peer_columns=["id","feature","value","reference_id","reference_first_year","reference_last_year",
                  "industry_rows","industry_companies","peer_reference","peer_reference_n","peer_reference_companies",
                  "peer_reference_first_year","peer_reference_last_year",
                  "peer_fallback_reason","peer_median","peer_q25","peer_q75","peer_mid_percentile","peer_deviation",
                  "peer_scale","scoring_version"]
    peers=detail[peer_columns].copy()
    peers=peers.merge(core[["id","industry","fy_end_year"]],on="id",validate="many_to_one")
    replay=historical_replay(root)
    history_replay=historical_indicator_replay(root)
    ok=not (replay.score_mismatches.any() or replay.feature_deviation_mismatches.any() or replay.reference_detail_mismatches.any()
            or replay.rank_order_inversions_excluding_tolerance_ties.any() or history_replay.mismatches.any())
    summary=dict(status="passed" if ok else "failed", scoring_version=VERSION,
                 input_dataset_version=feature_summary["dataset_version"], reference_id=REFERENCE_ID,
                 reference_policy="Frozen retrospective financial screening; no filing-date point-in-time claim. FY2018–22 reference; FY2023 validation; FY2024–26 historical test.",
                 training_first_fy=int(train.fy_end_year.min()), training_last_fy=int(train.fy_end_year.max()),
                 training_observations=len(train),training_companies=int(train.symbol.nunique()),
                 reference_only_rows=len(train), extended_observations=len(extended), core_eligible_observations=len(core),
                 receivables_gap_eligible=int(extended.receivables_gap_eligible.sum()),
                 inventory_gap_eligible=int(extended.inventory_gap_eligible.sum()),
                 both_working_capital_gaps_eligible=int(extended.both_working_capital_gaps_eligible.sum()),
                 both_gaps_and_core=int(core.both_working_capital_gaps_eligible.sum()),
                 scored_observations=len(scored),scored_companies=int(scored.symbol.nunique()),
                 scored_validation=int(scored.fy_end_year.eq(2023).sum()),
                 scored_historical_test=int(scored.fy_end_year.ge(2024).sum()),
                 quality_withheld=len(withheld),ranked_candidates=len(ranked),
                 peer_feature_rows=len(peers),industry_supported_feature_rows=int(peers.peer_fallback_reason.eq("").sum()),
                 pooled_fallback_feature_rows=int(peers.peer_fallback_reason.ne("").sum()),
                 fully_industry_supported_observations=int(peers.groupby("id").peer_fallback_reason.apply(lambda s:s.eq("").all()).sum()),
                 peer_fallback_reasons={str(k):int(v) for k,v in peers.loc[peers.peer_fallback_reason.ne(""),"peer_fallback_reason"].value_counts().items()},
                 history_coverage=history_coverage, historical_benchmark_methods=len(replay),
                 historical_score_matches=int(replay.score_matches.sum()),
                 historical_feature_matches=int(replay.feature_deviation_matches.sum()),
                 historical_reference_detail_matches=int(replay.reference_detail_matches.sum()),
                 historical_rank_matches=int(replay.ordinal_rank_matches.sum()),
                 historical_max_abs_difference=float(replay.max_abs_difference.max()),
                 historical_indicator_matches=int(history_replay.matches.sum()),
                 historical_indicator_mismatches=int(history_replay.mismatches.sum()),
                 review_budgets=[5,10,20,50],interpretation="Investigation prioritization and descriptive context only; no fraud or credit probability.")
    target.mkdir(parents=True,exist_ok=True)
    replay.to_csv(target/"historical_benchmark.csv",index=False,lineterminator="\n")
    history_replay.to_csv(target/"historical_indicator_benchmark.csv",index=False,lineterminator="\n")
    (target/"validation_summary.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    if not ok:
        raise ValueError(f"Archived benchmark differences require review: {target}")
    references=train[["id","symbol","fy_end_year","basis","industry",*CORE]].copy()
    references["reference_id"]=REFERENCE_ID
    references["dataset_version"]=feature_summary["dataset_version"]
    table_outputs={"statistical_scores":scores,"feature_statistical_contributions":detail,
                   "empirical_tail_scores":detail[["id","feature","value","direction","reference_id","reference_n","tail_left","tail_right","tie_count","out_of_range","empirical_signed","tail_directional"]],
                   "industry_comparisons":peers,"historical_indicators":history,"ranked_investigation_candidates":ranked,
                   "reference_population":references,"withheld_observations":withheld,"withheld_feature_reasons":withheld_features}
    with duckdb.connect() as db:
        for name,frame in table_outputs.items():
            db.from_df(frame).write_parquet(str(target/(name+".parquet")))
    input_fingerprints(root).to_csv(target/"input_manifest.csv",index=False,lineterminator="\n")
    return target


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    print(generate(args.root,args.output))


if __name__ == "__main__":
    main()
