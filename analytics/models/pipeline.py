"""Phase 1C.2 approved-model integration on frozen private application inputs."""
import argparse
import json
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from ..config import project_root
from ..data_catalog import CORE, dataset_path
from ..statistics.pipeline import load_feature_outputs, INPUTS as FEATURE_INPUTS
from ..statistics.scoring import rank_candidates, select_reference
from .isolation_forest import IF_FEATURES, fit_isolation, rank_isolation
from .cash_regression import CASH_FEATURES, CASH_TARGET, fit_cash, median_baseline
from .persistence import MODEL_VERSION, sha256, save_model, load_trusted_model
from .replay import ARCHIVE, replay_models, research_tables, cash_metrics

STAT_INPUTS=("reference_population","statistical_scores","ranked_investigation_candidates",
             "industry_comparisons","historical_indicators","withheld_observations")
KEY=["symbol","basis","fy_end_year"]
BUDGETS=(5,10,20,50)


def check_identity(frame, label):
    if "id" not in frame or frame.id.isna().any() or frame.id.duplicated().any():
        raise ValueError(f"{label}: missing or duplicate observation IDs")
    if set(KEY)<=set(frame.columns):
        if frame[KEY].isna().any().any() or frame.duplicated(KEY).any() or not frame.basis.eq("standalone").all():
            raise ValueError(f"{label}: incompatible financial observation identities")


def strict_join(left, right, *, label, complete=False):
    """Left join by ID, reject incompatible metadata and preserve original left order."""
    check_identity(left,"join base")
    check_identity(right,label)
    if not set(right.id)<=set(left.id) or (complete and set(right.id)!=set(left.id)):
        raise ValueError(f"{label}: observation membership differs")
    shared=[c for c in right if c in left and c!="id"]
    if shared:
        a=left.set_index("id").loc[right.id,shared].reset_index(drop=True)
        b=right[shared].reset_index(drop=True)
        for col in shared:
            same=a[col].eq(b[col]).fillna(False) | (a[col].isna()&b[col].isna())
            if not same.all():
                raise ValueError(f"{label}: conflicting {col} values")
    merged=left.merge(right.drop(columns=shared),on="id",how="left",validate="one_to_one",sort=False)
    if merged.id.tolist()!=left.id.tolist():
        raise ValueError(f"{label}: left observation order changed")
    return merged


def load_application(root):
    core,extended,eligibility,_,feature_summary=load_feature_outputs(root)
    folder=root/"analytics/phase_1c1"
    summary=json.loads((folder/"validation_summary.json").read_text(encoding="utf-8"))
    if summary["status"]!="passed" or summary["input_dataset_version"]!=feature_summary["dataset_version"]:
        raise ValueError("Validated Phase 1C.1 outputs with matching dataset version are required")
    frozen=pd.read_csv(folder/"input_manifest.csv").set_index("path")
    required=[f"analytics/phase_1b/{name}.parquet" for name in FEATURE_INPUTS]+["analytics/phase_1b/validation_summary.json"]
    if not frozen.index.is_unique or any(name not in frozen.index or sha256(root/name)!=frozen.loc[name,"sha256"] for name in required):
        raise ValueError("Phase 1B inputs no longer match the frozen statistical reference fingerprints")
    with duckdb.connect() as db:
        stats={name:db.read_parquet(str(folder/(name+".parquet"))).df() for name in STAT_INPUTS}
    for name in ("reference_population","statistical_scores","ranked_investigation_candidates","historical_indicators","withheld_observations"):
        check_identity(stats[name],name)
    ref=stats["reference_population"]
    scores=stats["statistical_scores"]
    ranked=stats["ranked_investigation_candidates"]
    train,targets=select_reference(core)
    if set(ref.id)!=set(train.id) or set(scores.id)!=set(targets.id) or set(ranked.id)!=set(targets.id):
        raise ValueError("Statistical frozen training/scoring membership differs from Phase 1B")
    if len(ref)!=412 or len(ranked)!=617 or len(extended)!=1082 or len(stats["withheld_observations"])!=53:
        raise ValueError("Unexpected Phase 1C.1 integration populations")
    if set(stats["withheld_observations"].id)!=(set(extended.id)-set(core.id)):
        raise ValueError("Statistical withheld population disagrees with feature eligibility")
    if not ref.reference_id.eq(summary["reference_id"]).all() or not ref.dataset_version.eq(feature_summary["dataset_version"]).all():
        raise ValueError("Reference identifier or dataset version differs")
    if not scores.reference_id.eq(summary["reference_id"]).all() or not scores.scoring_version.eq(summary["scoring_version"]).all():
        raise ValueError("Statistical score reference or version differs")
    strict_join(train,ref,label="frozen reference",complete=True)
    strict_join(targets,scores,label="statistical scores",complete=True)
    strict_join(scores,ranked,label="primary queue",complete=True)
    expected=rank_candidates(scores)
    columns=["id","Tail","rank","tie_count","tie_start_rank",*[f"top_{k}" for k in BUDGETS]]
    pd.testing.assert_frame_equal(ranked[columns].reset_index(drop=True),expected[columns].reset_index(drop=True),
                                  check_dtype=False)
    source=extended.set_index("id")
    reference=source.loc[ref.id].copy()
    candidates=source.loc[ranked.id].copy()
    gate=eligibility.pivot(index="id",columns="feature",values="eligible")
    if not set(CASH_FEATURES)<=set(gate.columns) or set(gate.index)!=set(source.index):
        raise ValueError("Incomplete cash predictor eligibility")
    for col,count in (("receivables_gap_eligible",9),("inventory_gap_eligible",12),("both_working_capital_gaps_eligible",6)):
        if int(extended[col].sum())!=count:
            raise ValueError(f"Working-capital eligibility changed: {col}")
    for feature,col in (("tr_gap","receivables_gap_eligible"),("stock_gap","inventory_gap_eligible")):
        if not gate.loc[source.index,feature].eq(source[col]).all():
            raise ValueError(f"Working-capital eligibility membership differs: {feature}")
    if int(core.both_working_capital_gaps_eligible.sum())!=5:
        raise ValueError("Joint core/working-capital eligibility changed")
    return extended,reference,candidates,gate,stats,summary


def _ridge_eligible(frame, gates):
    available=np.isfinite(frame[[*CASH_FEATURES,CASH_TARGET]].to_numpy(dtype=float,na_value=np.nan)).all(axis=1)
    approved=gates.loc[frame.index,[*CASH_FEATURES,CASH_TARGET]].fillna(False).all(axis=1)
    return frame.core_eligible.astype(bool)&approved&available


def application_score(reference,candidates,gates):
    """Train only on the frozen reference and score eligible later observations."""
    if set(reference.index)&set(candidates.index) or not reference.fy_end_year.between(2018,2022).all() or not candidates.fy_end_year.between(2023,2026).all():
        raise ValueError("Frozen chronological boundary violation")
    if not reference.core_eligible.all() or not candidates.core_eligible.all():
        raise ValueError("Models require core screening eligibility")
    ridge_train=reference.loc[_ridge_eligible(reference,gates)]
    valid=_ridge_eligible(candidates,gates)
    ridge_targets=candidates.loc[valid]
    with threadpool_limits(limits=1):
        isolation=fit_isolation(reference[list(IF_FEATURES)])
        ridge=fit_cash(ridge_train[list(CASH_FEATURES)],ridge_train[CASH_TARGET])
        raw=isolation.score(candidates[list(IF_FEATURES)])
        ranked=rank_isolation(raw)
        diagnostics=isolation.diagnostic(candidates[list(IF_FEATURES)])
        cash_scored=ridge.score(ridge_targets[list(CASH_FEATURES)],ridge_targets[CASH_TARGET])
    baseline=median_baseline(candidates[CASH_TARGET],ridge.training_median)
    cash=baseline.join(cash_scored.drop(columns=baseline.columns),how="left",validate="one_to_one")
    cash["actual_cash_yield"]=candidates[CASH_TARGET]
    cash["ridge_input_eligible"]=valid
    cash["ridge_prediction_eligible"]=cash.ridge_prediction_eligible.fillna(False).astype(bool)
    cash["ridge_within_training_support"]=cash.ridge_within_training_support.fillna(False).astype(bool)
    cash["ridge_eligibility_reason"]=np.select([~valid,~cash.ridge_within_training_support],
                                                ["predictor_quality_or_missing","outside_training_predictor_support"],default="eligible")
    # A separate weak-cash residual order, never used to break statistical ties.
    residual_order=cash.loc[cash.ridge_prediction_eligible].rename_axis("id").reset_index().sort_values(
        ["ridge_weak_cash_score","id"],ascending=[False,True])
    cash["ridge_weak_cash_rank"]=pd.Series(np.arange(1,len(residual_order)+1),index=residual_order.id)
    return isolation,ridge,ridge_train,ridge_targets,ranked,diagnostics,cash


def _identity(frame, source):
    """Attach stable financial identity to model outputs before joining."""
    if "id" not in frame:
        frame=frame.rename_axis("id").reset_index()
    identity=source.reset_index()[["id",*KEY]]
    return strict_join(frame,identity.loc[identity.id.isin(frame.id)],label="model identity",complete=True)


def agreement(primary, isolation_scores):
    """Independent budget overlap; statistical ordering is never modified."""
    left=primary[["id","rank","Tail",*[f"top_{k}" for k in BUDGETS]]]
    right=isolation_scores[["id","if_rank","if_anomaly_score",*[f"if_top_{k}" for k in BUDGETS]]]
    rows=strict_join(left,right,label="independent rank agreement",complete=True)
    summary=[]
    for k in BUDGETS:
        stat=rows[f"top_{k}"].astype(bool)
        ml=rows[f"if_top_{k}"].astype(bool)
        rows[f"agreement_{k}"]=np.select([stat&ml,stat&~ml,~stat&ml],["both","statistical_only","isolation_only"],default="neither")
        summary.append(dict(budget=k,both=int((stat&ml).sum()),statistical_only=int((stat&~ml).sum()),
                            isolation_only=int((~stat&ml).sum()),neither=int((~stat&~ml).sum()),
                            statistical_selected=int(stat.sum()),isolation_selected=int(ml.sum())))
    return rows,pd.DataFrame(summary)


def industry_wide(peers,candidate_ids):
    columns=["peer_reference","peer_reference_n","peer_reference_companies","peer_first_year",
             "peer_last_year","peer_fallback_reason","peer_median","peer_q25","peer_q75","peer_mid_percentile","peer_deviation"]
    # Source column names in the frozen Phase 1C.1 schema.
    peers=peers.rename(columns={"peer_reference_first_year":"peer_first_year","peer_reference_last_year":"peer_last_year"})
    if peers.duplicated(["id","feature"]).any() or set(peers.id)!=set(candidate_ids):
        raise ValueError("Industry-relative detail membership differs")
    if set(peers.feature)!=set(CORE) or not peers.groupby("id").feature.nunique().eq(len(CORE)).all():
        raise ValueError("Incomplete industry context")
    out=peers.pivot(index="id",columns="feature",values=columns)
    out.columns=[f"{feature}_{field}" for field,feature in out.columns]
    # Pandas pivot across mixed column dtypes can create object columns; recover
    # the original column dtype before DuckDB serializes the wide frame.
    for column in out:
        field=next(c for c in columns if column.endswith("_"+c))
        out[column]=out[column].astype(peers[field].dtype)
    return out.reset_index()


def integrate(extended,reference,candidates,stats,if_scores,cash,agreement_rows):
    identity=extended.set_index("id")
    if_scores=_identity(if_scores,identity)
    cash=_identity(cash,identity)
    integrated=strict_join(extended,stats["historical_indicators"],label="historical detail",complete=True)
    integrated=strict_join(integrated,stats["ranked_investigation_candidates"],label="primary statistical queue")
    integrated=strict_join(integrated,stats["withheld_observations"],label="financial quality restrictions")
    peers=stats["industry_comparisons"]
    # Validate each long peer observation key before pivoting away metadata.
    peer_identity=peers[["id","industry","fy_end_year"]].drop_duplicates()
    strict_join(candidates.reset_index(),peer_identity,label="industry identity",complete=True)
    integrated=strict_join(integrated,industry_wide(peers,candidates.index),label="industry context")
    integrated=strict_join(integrated,if_scores,label="Isolation Forest")
    integrated=strict_join(integrated,cash,label="RidgePlus cash")
    integrated=strict_join(integrated,agreement_rows,label="budget agreement")
    integrated["population_status"]=np.select([integrated.id.isin(reference.index),integrated.id.isin(candidates.index)],
                                                ["reference_only","scored_candidate"],default="quality_withheld")
    integrated["if_score_eligible"]=integrated.id.isin(if_scores.id)
    for field in ("ridge_input_eligible","ridge_prediction_eligible","ridge_within_training_support"):
        integrated[field]=integrated[field].fillna(False).astype(bool)
    integrated["ridge_eligibility_reason"]=integrated.ridge_eligibility_reason.fillna(integrated.population_status)
    integrated["model_version"]=MODEL_VERSION
    integrated["model_reference_id"]=stats["reference_population"].reference_id.iloc[0]
    queue=integrated.loc[integrated["rank"].notna()].sort_values("rank").reset_index(drop=True)
    columns=["id","Tail","rank","tie_count","tie_start_rank",*[f"top_{k}" for k in BUDGETS]]
    pd.testing.assert_frame_equal(queue[columns],stats["ranked_investigation_candidates"][columns].reset_index(drop=True),
                                  check_dtype=False)
    if integrated.loc[integrated.population_status.ne("scored_candidate"),["if_anomaly_score","ridge_expected_cash_yield"]].notna().any().any():
        raise ValueError("ML scores leaked into training-only or withheld rows")
    return integrated,queue


def evaluate_application(cash,candidates):
    rows=[]
    for part,mask in (("validation_FY2023",candidates.fy_end_year.eq(2023)),
                      ("historical_test_FY2024_26",candidates.fy_end_year.ge(2024))):
        cohort=cash.loc[mask&cash.ridge_prediction_eligible]
        if cohort.empty:
            continue
        for name,col in (("RidgePlus_cash","ridge_expected_cash_yield"),("Median_cash","median_cash_prediction")):
            rows.append(dict(model=name,partition=part,population="application_common_supported_predictor_envelope",
                             observations=len(cohort),**cash_metrics(cohort.actual_cash_yield,cohort[col])))
    return pd.DataFrame(rows)


def input_fingerprints(root):
    paths=[root/"analytics/phase_1b"/(name+".parquet") for name in FEATURE_INPUTS]
    paths += [root/"analytics/phase_1c1"/(name+".parquet") for name in STAT_INPUTS]
    paths += [root/"analytics/phase_1b/validation_summary.json",root/"analytics/phase_1c1/validation_summary.json"]
    paths += [root/p for p in ARCHIVE.values()]+[dataset_path(n,root) for n in ("f1","extended","pat_matrix")]
    return {p.relative_to(root).as_posix():sha256(p) for p in paths}


def generate(root=None,output=None):
    root=project_root(root)
    target=Path(output).resolve() if output else root/"analytics/phase_1c2"
    repository=Path(__file__).resolve().parents[2]
    if target.is_relative_to(repository) and not target.is_relative_to(repository/".local-data"):
        raise ValueError("Private model artifacts and datasets must remain under .local-data")
    extended,reference,candidates,gates,stats,summary=load_application(root)
    fingerprints=input_fingerprints(root)
    isolation,ridge,ridge_train,ridge_targets,if_scores,diagnostic,cash=application_score(reference,candidates,gates)
    ref=summary["reference_id"]
    if_scores=if_scores.assign(if_model_version=MODEL_VERSION,if_reference_id=ref,
                               if_feature_configuration=" ".join(IF_FEATURES),if_score_eligible=True,
                               dataset_version=summary["input_dataset_version"])
    cash=cash.assign(ridge_model_version=MODEL_VERSION,ridge_reference_id=ref,
                     ridge_predictor_configuration=" ".join(CASH_FEATURES),ridge_target=CASH_TARGET,
                     dataset_version=summary["input_dataset_version"])
    diagnostic=diagnostic.assign(model_version=MODEL_VERSION,reference_id=ref,dataset_version=summary["input_dataset_version"])
    comparisons,agreement_summary=agreement(stats["ranked_investigation_candidates"],if_scores)
    integrated,queue=integrate(extended,reference,candidates,stats,if_scores,cash,comparisons)
    evaluation=evaluate_application(cash,candidates)
    working=extended.loc[extended.receivables_gap_eligible|extended.inventory_gap_eligible,
        ["id",*KEY,"core_eligible","dataset_version","receivables_gap_eligible","inventory_gap_eligible",
         "both_working_capital_gaps_eligible","tr_gap","stock_gap"]].copy()
    working["tr_gap"]=working.tr_gap.where(working.receivables_gap_eligible)
    working["stock_gap"]=working.stock_gap.where(working.inventory_gap_eligible)
    replay=replay_models(root)
    target.mkdir(parents=True,exist_ok=True)
    replay.to_csv(target/"historical_model_validation.csv",index=False,lineterminator="\n")
    if replay.mismatches.any():
        raise ValueError(f"Historical model parity failed; inspect {target/'historical_model_validation.csv'}")
    model_dir=target/"models"
    version=summary["input_dataset_version"]
    # Per-model training cohort fingerprints include exact ordered input values.
    model_inputs={k:v for k,v in fingerprints.items() if k.startswith(("analytics/phase_1b/","analytics/phase_1c1/reference_population"))}
    artifact_if,info_if=save_model(isolation,model_dir,"IF_signed",reference,version,ref,model_inputs)
    artifact_ridge,info_ridge=save_model(ridge,model_dir,"RidgePlus_cash",ridge_train,version,ref,model_inputs)
    reloaded_if=load_trusted_model(artifact_if,info_if,info_if["artifact_sha256"],trusted=True)
    reloaded_ridge=load_trusted_model(artifact_ridge,info_ridge,info_ridge["artifact_sha256"],trusted=True)
    pd.testing.assert_frame_equal(isolation.score(candidates[list(IF_FEATURES)]),
                                  reloaded_if.score(candidates[list(IF_FEATURES)]))
    pd.testing.assert_frame_equal(ridge.score(ridge_targets[list(CASH_FEATURES)],ridge_targets[CASH_TARGET]),
                                  reloaded_ridge.score(ridge_targets[list(CASH_FEATURES)],ridge_targets[CASH_TARGET]))
    pd.testing.assert_frame_equal(isolation.diagnostic(candidates[list(IF_FEATURES)]),
                                  reloaded_if.diagnostic(candidates[list(IF_FEATURES)]))
    names={"isolation_forest_scores":_identity(if_scores,extended.set_index("id")),
           "isolation_forest_diagnostics":diagnostic,
           "ridge_cash_predictions":_identity(cash,extended.set_index("id")),
           "model_rank_agreement":comparisons,"integrated_analytical_dataset":integrated,
           "working_capital_context":working,
           "integrated_primary_queue":queue,
           "model_training_membership":reference.reset_index()[["id",*KEY]].assign(
               if_training_member=True,ridge_training_member=lambda x:x.id.isin(ridge_train.index),
               reference_id=ref,dataset_version=version,model_version=MODEL_VERSION),
           **{"historical_"+name:frame for name,frame in research_tables(root).items()}}
    schemas={}
    with duckdb.connect() as db:
        for name,frame in names.items():
            path=target/(name+".parquet")
            db.from_df(frame).write_parquet(str(path))
            relation=db.read_parquet(str(path))
            keys=["id","feature"] if name=="isolation_forest_diagnostics" else ["id"] if "id" in frame and not name.startswith("historical_") else []
            if keys and frame.duplicated(keys).any():
                raise ValueError(f"{name}: generated output key is not unique")
            schemas[path.name]={"rows":len(frame),"application_unique_key":keys,
                                "columns":[{"name":column,"type":str(kind)} for column,kind in zip(relation.columns,relation.types)]}
    (target/"output_schema.json").write_text(json.dumps(schemas,indent=2)+"\n",encoding="utf-8")
    agreement_summary.to_csv(target/"model_agreement_summary.csv",index=False,lineterminator="\n")
    evaluation.to_csv(target/"application_cash_evaluation.csv",index=False,lineterminator="\n")
    pd.DataFrame([{"path":p,"sha256":v} for p,v in sorted(fingerprints.items())]).to_csv(target/"input_manifest.csv",index=False,lineterminator="\n")
    (target/"model_metadata.json").write_text(json.dumps([info_if,info_ridge],indent=2,allow_nan=False)+"\n",encoding="utf-8")
    research_contract={
        "source":"Archived Phase 0C.2 research outputs; Phase 0C.3 real investigation review.",
        "population_fields":"design (time or company-grouped firm), config (F0 original, F1 PAT-corrected, other archived feature/panel configurations), part (valid/test), model, family",
        "synthetic_trial_fields":"scenario, level (0/1/2), trial (0/1/2), positive injected rows, controls real unchanged rows. The archived simulation starts with real controls, samples approximately 12% for each scenario trial, and uses severity w=[.02,.06,.15][level] times uniform(.85,1.15). Amount= w*closing assets. Seed=19027+(1000 for valid or 2000 for test)+100*scenario_index+10*level+trial. Dataset membership and feature configuration are in the archived evaluation_splits and feature_configurations outputs; screen variants use the screened subset.",
        "synthetic_scenarios_ordered":{"profit":"PAT + amount","cash":"CFO - amount","expansion":"closing assets * (1+3*w)","accrual":"PAT + .65*amount, CFO - .65*amount","joint":"sales * (1+w), assets * (1+1.5*w), PAT + .45*amount, CFO - .5*amount","prior_sales":"previous sales / (1+4*w)","receivables":"trade receivables + amount","inventory":"inventory + amount","liquidity":"current liabilities + amount"},
        "synthetic_metrics":"AP is tie-aware average precision over injected positives. AUC is ROC area for injected positives vs unchanged controls. F1 uses validation-selected threshold. p/r at 5,10,20,50 or fractional population budgets credit ties fractionally at the boundary. Aggregate metrics are averages over archived synthetic trials.",
        "regression_metrics":"MAE/RMSE/R2 evaluate conditional predictions against unchanged real observations; p05, median, p95 describe actual minus expected residuals.",
        "real_case_investigations":"Targeted historical financial/source investigations, not labels of fraud or credit outcomes.",
        "deferred_models":"LOF, One-Class SVM, PCA and working-capital Huber records are historical evaluation only. None were refitted.",
        "application_scores":"Separate retrospective frozen eligible population; no synthetic performance metrics or calibrated risk estimates."
    }
    (target/"research_evaluation_metadata.json").write_text(json.dumps(research_contract,indent=2)+"\n",encoding="utf-8")
    result=dict(status="passed",model_version=MODEL_VERSION,dataset_version=version,reference_id=ref,
                population_policy="Frozen retrospective FY2018–22 training; FY2023 and FY2024–26 scoring; no filing-date forecasting.",
                extended_rows=len(extended),reference_only=len(reference),statistical_candidates=len(candidates),
                quality_withheld=int(integrated.population_status.eq("quality_withheld").sum()),
                if_training=len(reference),if_scored=len(if_scores),ridge_training=len(ridge_train),
                ridge_input_eligible=len(ridge_targets),ridge_supported_predictions=int(cash.ridge_prediction_eligible.sum()),
                ridge_outside_support=int((cash.ridge_input_eligible&~cash.ridge_prediction_eligible).sum()),
                median_baseline_coverage=int(cash.median_cash_prediction.notna().sum()),
                agreement=agreement_summary.to_dict("records"),
                integrated_rows=len(integrated),integrated_columns=len(integrated.columns),
                primary_queue_rows=len(queue),primary_ranking_unchanged=True,
                working_capital_eligibility={"receivables_gap":9,"inventory_gap":12,"both":6,"both_and_core":5},
                archived_comparison_values=int(replay["values"].sum()),archived_matches=int(replay.matched.sum()),
                archived_mismatches=int(replay.mismatches.sum()),archived_max_abs_difference=float(replay.max_abs_difference.max()),
                historical_tolerance={"relative":1e-9,"absolute":1e-9},
                model_reload_predictions_identical=True,application_cash_evaluation=evaluation.to_dict("records"),
                limitation="Secondary novelty and conditional cash diagnostics only. Extrapolated Ridge predictions are diagnostic and excluded from operational residuals.")
    (target/"validation_summary.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    return target


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    print(generate(args.root,args.output))


if __name__=="__main__":
    main()
