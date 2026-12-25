"""Numerical replay of the approved models on the original F1 research split."""
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from threadpoolctl import threadpool_limits

from ..data_catalog import dataset_path
from .isolation_forest import IF_FEATURES, fit_isolation
from .cash_regression import CASH_FEATURES, CASH_TARGET, fit_cash

P = "feasibility/phase_0c2/results/"
ARCHIVE = {
    "real_rankings": P+"real_anomaly_rankings.csv",
    "regression_metrics": P+"regression_results.csv",
    "model_comparison": P+"model_comparison.csv",
    "synthetic_trials": P+"synthetic_anomaly_results.csv",
    "validation_selection": P+"validation_selection.csv",
    "dataset_configurations": P+"dataset_configurations.csv",
    "feature_configurations": P+"feature_configurations.csv",
    "evaluation_splits": P+"evaluation_splits.csv",
    "perturbations": P+"perturbations.csv",
    "case_investigations": "feasibility/phase_0c3/results/real_case_investigations.csv",
}
RTOL = ATOL = 1e-9


def _real_values(f1, matrix):
    # Original experiment.simulate recalculated real validation/test values
    # directly from versioned amounts (including PAT_v1 corrections).
    result=f1.copy().reset_index(drop=True)
    amounts=matrix.loc[result.id].reset_index(drop=True)
    result["sales_growth"]=amounts.revenue_from_operations/amounts.prev_sales-1
    result["asset_growth"]=amounts.total_assets/amounts.prev_assets-1
    result["net_margin"]=amounts.profit_for_year/amounts.revenue_from_operations
    result["ocf_assets"]=amounts.cfo/amounts.total_assets
    average=(amounts.total_assets+amounts.prev_assets)/2
    result["accruals"]=(amounts.profit_for_year-amounts.cfo)/average
    result["asset_turnover"]=amounts.revenue_from_operations/average
    return result.set_index("id")


def cash_metrics(actual,predicted):
    return dict(mae=float(mean_absolute_error(actual,predicted)),
                rmse=float(np.sqrt(mean_squared_error(actual,predicted))),
                r2=float(r2_score(actual,predicted)) if len(actual)>1 else None)


def _compare(label, design, part, actual, expected):
    actual=np.asarray(actual,dtype=float);expected=np.asarray(expected,dtype=float)
    if actual.shape!=expected.shape or not np.isfinite(actual).all() or not np.isfinite(expected).all():
        raise ValueError(f"{label}: archival comparison shape or finite-value mismatch")
    matched=np.isclose(actual,expected,rtol=RTOL,atol=ATOL)
    return {"comparison":label,"design":design,"partition":part,"values":int(matched.size),
            "matched":int(matched.sum()),"mismatches":int((~matched).sum()),
            "max_abs_difference":float(np.max(np.abs(actual-expected))) if actual.size else 0.0}


def _archived_rank(scores):
    order=np.argsort(-np.asarray(scores),kind="stable")
    rank=np.empty(len(order),dtype=int)
    rank[order]=np.arange(1,len(order)+1)
    return rank


def replay_models(root):
    root=Path(root)
    f1=pd.read_csv(dataset_path("f1",root))
    extended=pd.read_csv(dataset_path("extended",root)).set_index("id")
    matrix=pd.read_csv(dataset_path("pat_matrix",root)).set_index("id")
    if not (f1.id.is_unique and extended.index.is_unique and matrix.index.is_unique) or set(f1.id)!=set(extended.index) or set(f1.id)!=set(matrix.index):
        raise ValueError("Original F1 model population does not match archived inputs")
    f1["asset_turnover"]=f1.id.map(extended.asset_turnover)
    rank=pd.read_csv(root/ARCHIVE["real_rankings"]).query("config=='F1' and part=='test'")
    metrics=pd.read_csv(root/ARCHIVE["regression_metrics"]).query("config=='F1'")
    perturb=pd.read_csv(root/ARCHIVE["perturbations"]).query("model=='IF_signed'")
    rows=[]
    with threadpool_limits(limits=1):
        for design in ("time","firm"):
            train=f1.loc[f1[design].eq("train")].set_index("id")
            if design=="time" and not train.fy_end_year.between(2018,2022).all():
                raise ValueError("Archived time training split is invalid")
            if design=="firm" and f1.groupby("symbol").firm.nunique().max()!=1:
                raise ValueError("Archived company grouping is invalid")
            isolation=fit_isolation(train[list(IF_FEATURES)])
            ridge=fit_cash(train[list(CASH_FEATURES)],train[CASH_TARGET])
            for part in ("valid","test"):
                test=_real_values(f1.loc[f1[design].eq(part)],matrix)
                if set(test.index)&set(train.index) or (design=="firm" and set(test.symbol)&set(train.symbol)):
                    raise ValueError("Archived training leakage")
                cash=ridge.score(test[list(CASH_FEATURES)],test[CASH_TARGET],suppress_out_of_support=False)
                for name,pred,residual,score in (
                    ("RidgePlus_cash","ridge_expected_cash_yield","ridge_cash_residual","ridge_weak_cash_score"),
                    ("Median_cash","median_cash_prediction","median_cash_residual","median_weak_cash_score")):
                    g=metrics.loc[metrics.design.eq(design)&metrics.part.eq(part)&metrics.model.eq(name)]
                    if len(g)!=1:raise ValueError("Missing historical regression metrics")
                    expected=g.iloc[0]
                    measured=cash_metrics(cash.actual_cash_yield,cash[pred])
                    residual_quantiles=np.quantile(cash[residual],[.05,.5,.95])
                    fields=["mae","rmse","r2","p05","median","p95"]
                    rows.append(_compare(name+"_evaluation",design,part,
                                         [measured["mae"],measured["rmse"],measured["r2"],*residual_quantiles],
                                         expected[fields].to_numpy(dtype=float)))
                    if part=="test":
                        archived=rank.loc[rank.design.eq(design)&rank.model.eq(name)].set_index("id")
                        if set(archived.index)!=set(test.index):raise ValueError("Historical cash score membership differs")
                        archived=archived.reindex(test.index)
                        for observed,saved in [("actual_cash_yield","actual"),(pred,"expected"),(residual,"residual"),(score,"score")]:
                            rows.append(_compare(name+"_"+saved,design,part,cash[observed],archived[saved]))
                        rows.append(_compare(name+"_rank",design,part,_archived_rank(cash[score]),archived["rank"]))
                if part=="test":
                    raw=isolation.score(test[list(IF_FEATURES)])
                    archived=rank.loc[rank.design.eq(design)&rank.model.eq("IF_signed")].set_index("id")
                    if set(archived.index)!=set(test.index):raise ValueError("Historical IF score membership differs")
                    archived=archived.reindex(test.index)
                    rows.append(_compare("IF_signed_score",design,part,raw.if_anomaly_score,archived.score))
                    rows.append(_compare("IF_signed_rank",design,part,_archived_rank(raw.if_anomaly_score),archived["rank"]))
                    if design=="time":
                        diag=isolation.diagnostic(test[list(IF_FEATURES)]).set_index(["id","feature"])
                        old=perturb.set_index(["id","feature"])
                        if not old.index.is_unique or set(old.index)!=set(diag.index):raise ValueError("Archived IF diagnostic keys differ")
                        old=old.reindex(diag.index)
                        rows.append(_compare("IF_signed_median_replacement_impact",design,part,
                                             diag.median_replacement_impact,old.impact))
    return pd.DataFrame(rows)


def research_tables(root):
    """Preserve archived evaluation rows and label their population and provenance."""
    tables={}
    kinds={
        "model_comparison":"historical_synthetic_trial_aggregate",
        "synthetic_trials":"historical_synthetic_scenario_trial",
        "validation_selection":"historical_validation_model_selection",
        "regression_metrics":"historical_real_conditional_regression_evaluation",
        "real_rankings":"historical_real_financial_scoring",
        "dataset_configurations":"historical_research_dataset_configuration",
        "feature_configurations":"historical_research_feature_configuration",
        "evaluation_splits":"historical_research_observation_membership",
        "case_investigations":"historical_real_case_investigations",
        "perturbations":"historical_noncausal_median_replacement_diagnostic",
    }
    for name,path in ARCHIVE.items():
        table=pd.read_csv(Path(root)/path)
        table["evaluation_kind"]=kinds[name]
        table["source_artifact"]=path
        table["research_version"]="Phase_0C3_case_review" if name=="case_investigations" else "Phase_0C2_archived"
        tables[name]=table
    return tables
