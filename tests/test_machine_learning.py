import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from analytics.config import project_root
from analytics.models.preprocessing import fit_preprocessor, signed_log
from analytics.models.isolation_forest import IF_FEATURES, fit_isolation, rank_isolation
from analytics.models.cash_regression import CASH_FEATURES, CASH_TARGET, fit_cash, median_baseline
from analytics.models.persistence import save_model, load_trusted_model, sha256
from analytics.models.pipeline import application_score, strict_join, agreement, generate


def training_frame(n=40):
    rng=np.random.default_rng(11)
    ids=pd.Index([f"TEST{i}_2022" for i in range(n)],name="id")
    frame=pd.DataFrame(rng.normal(size=(n,len(IF_FEATURES))),columns=IF_FEATURES,index=ids)
    frame["asset_turnover"]=rng.uniform(.2,2.,n)
    frame["symbol"]=[f"TEST{i}" for i in range(n)]
    frame["basis"]="standalone"
    frame["fy_end_year"]=2022
    frame["core_eligible"]=True
    return frame


class PreprocessingAndModelTests(unittest.TestCase):
    def test_training_only_signed_and_log_transform(self):
        train=training_frame()
        frame=train[list(IF_FEATURES)]
        transform=fit_preprocessor(frame,IF_FEATURES,"signed_asinh")
        values=frame.to_numpy()
        q25,med,q75=np.percentile(values,[25,50,75],axis=0)
        mad=1.4826*np.median(abs(values-med),axis=0)
        expected=np.where(mad>1e-10,mad,np.where(q75>q25,(q75-q25)/1.349,1))
        np.testing.assert_allclose(transform.scale,expected)
        holdout=frame.iloc[:2]*100000
        snapshot=deepcopy(transform)
        transform.transform(holdout)
        self.assertEqual(transform,snapshot)
        np.testing.assert_allclose(transform.transform(frame),np.arcsinh(values/expected))

        cash=train[list(CASH_FEATURES)]
        logfit=fit_preprocessor(cash,CASH_FEATURES,"signed_log_robust")
        logged=signed_log(cash.to_numpy())
        lo,med,hi=np.percentile(logged,[25,50,75],axis=0)
        np.testing.assert_allclose(logfit.center,med)
        np.testing.assert_allclose(logfit.scale,hi-lo)
        np.testing.assert_allclose(logfit.transform(cash),(logged-med)/(hi-lo))

    def test_degenerate_scale_and_schema_rejection(self):
        train=training_frame()[list(IF_FEATURES)]
        train.iloc[:,0]=0.
        fit=fit_preprocessor(train,IF_FEATURES,"signed_asinh")
        self.assertEqual(fit.scale[0],1.)
        self.assertEqual(fit.scale_source[0],"archived_unit_fallback")
        with self.assertRaisesRegex(ValueError,"ordering"):
            fit.transform(train[train.columns[::-1]])
        for bad in (np.nan,np.inf,-np.inf):
            invalid=train.copy()
            invalid.iloc[0,0]=bad
            with self.assertRaisesRegex(ValueError,"finite"):
                fit.transform(invalid)
        with self.assertRaisesRegex(ValueError,"identity"):
            fit.transform(pd.concat([train,train.iloc[[0]]]))

    def test_isolation_orientation_seed_sampling_and_diagnostic(self):
        data=training_frame()[list(IF_FEATURES)]
        model=fit_isolation(data)
        again=fit_isolation(data)
        test=data.iloc[:5].copy()
        result=model.score(test)
        self.assertEqual(model.estimator.n_estimators,128)
        self.assertEqual(model.estimator.max_samples_,40)
        self.assertEqual(model.estimator.random_state,19027)
        np.testing.assert_array_equal(result.if_raw_score,-result.if_anomaly_score)
        np.testing.assert_array_equal(result.if_raw_score,model.estimator.score_samples(model.preprocessing.transform(test)))
        pd.testing.assert_frame_equal(result,again.score(test))
        diagnostic=model.diagnostic(test)
        self.assertEqual(len(diagnostic),25)
        self.assertTrue(diagnostic.financial_identity_warning.all())
        feature=IF_FEATURES[0]
        altered=model.preprocessing.transform(test)
        altered[:,0]=model.preprocessing.transformed_median[0]
        impact=result.if_anomaly_score.to_numpy()+model.estimator.score_samples(altered)
        observed=diagnostic.loc[diagnostic.feature.eq(feature)].set_index("id").loc[test.index]
        np.testing.assert_allclose(observed.median_replacement_impact,impact)

    def test_cash_target_leakage_residual_and_support(self):
        train=training_frame()
        model=fit_cash(train[list(CASH_FEATURES)],train[CASH_TARGET])
        self.assertEqual(model.estimator.alpha,5.0)
        self.assertTrue(model.estimator.fit_intercept)
        self.assertNotIn("accruals",CASH_FEATURES)
        self.assertNotIn("ocf_margin",CASH_FEATURES)
        self.assertNotIn(CASH_TARGET,CASH_FEATURES)
        actual=train[CASH_TARGET].iloc[:3]
        test=train[list(CASH_FEATURES)].iloc[:3].copy()
        test.iloc[-1,0]=test.iloc[-1,0]+1000.
        scored=model.score(test,actual)
        self.assertTrue(scored.ridge_prediction_eligible.iloc[0])
        self.assertFalse(scored.ridge_prediction_eligible.iloc[-1])
        self.assertTrue(pd.isna(scored.ridge_expected_cash_yield.iloc[-1]))
        self.assertTrue(pd.isna(scored.ridge_weak_cash_score.iloc[-1]))
        self.assertTrue(np.isfinite(scored.ridge_raw_prediction_diagnostic.iloc[-1]))
        self.assertAlmostEqual(scored.ridge_cash_residual.iloc[0],
                               actual.iloc[0]-scored.ridge_expected_cash_yield.iloc[0])
        self.assertAlmostEqual(scored.ridge_weak_cash_score.iloc[0],-scored.ridge_cash_residual.iloc[0])
        self.assertAlmostEqual(scored.median_cash_prediction.iloc[-1],np.median(train[CASH_TARGET]))
        baseline=median_baseline(actual,np.median(train[CASH_TARGET]))
        np.testing.assert_allclose(baseline.median_cash_residual,actual-np.median(train[CASH_TARGET]))
        with self.assertRaisesRegex(ValueError,"target"):
            fit_cash(train[list(CASH_FEATURES)],train.accruals)
        with self.assertRaisesRegex(ValueError,"ordering"):
            fit_cash(train[["sales_growth","asset_growth","net_margin","ocf_assets"]],train[CASH_TARGET])
        with self.assertRaisesRegex(ValueError,"target"):
            model.score(test,actual.iloc[::-1])

    def test_local_persistence_and_trust_validation(self):
        train=training_frame()
        models=[("IF_signed",fit_isolation(train[list(IF_FEATURES)]),list(IF_FEATURES)),
                ("RidgePlus_cash",fit_cash(train[list(CASH_FEATURES)],train[CASH_TARGET]),list(CASH_FEATURES))]
        with tempfile.TemporaryDirectory() as tmp:
            for name,model,features in models:
                artifact,info=save_model(model,tmp,name,train,"fixture","reference")
                recorded=json.loads((Path(tmp)/(name+".json")).read_text())
                self.assertEqual(sha256(artifact),recorded["artifact_sha256"])
                with self.assertRaisesRegex(ValueError,"Untrusted"):
                    load_trusted_model(artifact,recorded,recorded["artifact_sha256"])
                with self.assertRaisesRegex(ValueError,"checksum"):
                    load_trusted_model(artifact,recorded,"bad",trusted=True)
                corrupt=deepcopy(recorded);corrupt["feature_order"].reverse()
                with self.assertRaisesRegex(ValueError,"schema"):
                    load_trusted_model(artifact,corrupt,recorded["artifact_sha256"],trusted=True)
                restored=load_trusted_model(artifact,recorded,recorded["artifact_sha256"],trusted=True)
                sample=train[features].iloc[:3]
                if name=="IF_signed":
                    pd.testing.assert_frame_equal(model.score(sample),restored.score(sample))
                else:
                    actual=train[CASH_TARGET].iloc[:3]
                    pd.testing.assert_frame_equal(model.score(sample,actual),restored.score(sample,actual))


class IntegrationTests(unittest.TestCase):
    def test_strict_join_identity_order_and_duplicates(self):
        base=pd.DataFrame({"id":["B_2024","A_2024"],"symbol":["B","A"],"basis":["standalone"]*2,
                           "fy_end_year":[2024]*2,"rank":[1,2]})
        right=pd.DataFrame({"id":["A_2024","B_2024"],"symbol":["A","B"],"basis":["standalone"]*2,
                            "fy_end_year":[2024]*2,"score":[.2,.3]})
        joined=strict_join(base,right,label="test",complete=True)
        self.assertEqual(joined.id.tolist(),base.id.tolist())
        self.assertEqual(joined.score.tolist(),[.3,.2])
        with self.assertRaisesRegex(ValueError,"duplicate"):
            strict_join(base,pd.concat([right,right.iloc[[0]]]),label="test")
        with self.assertRaisesRegex(ValueError,"incompatible"):
            strict_join(base,right.assign(basis="consolidated"),label="test")
        with self.assertRaisesRegex(ValueError,"conflicting"):
            strict_join(base,right.assign(fy_end_year=2023),label="test")
        with self.assertRaisesRegex(ValueError,"conflicting"):
            strict_join(base,right.assign(rank=[1,2]),label="test")

    def test_ridge_feature_gate_and_chronology(self):
        reference=training_frame()
        candidates=reference.iloc[:2].copy()
        candidates.index=pd.Index(["TEST0_2024","TEST1_2024"],name="id")
        candidates["fy_end_year"]=2024
        keys=reference.index.append(candidates.index)
        gates=pd.DataFrame(True,index=keys,columns=[*IF_FEATURES,"asset_turnover"])
        gates.loc["TEST1_2024","asset_turnover"]=False
        _,_,_,_,ranked,_,cash=application_score(reference,candidates,gates)
        self.assertEqual(len(ranked),2)
        self.assertTrue(cash.loc["TEST0_2024","ridge_input_eligible"])
        self.assertFalse(cash.loc["TEST1_2024","ridge_input_eligible"])
        self.assertTrue(pd.isna(cash.loc["TEST1_2024","ridge_expected_cash_yield"]))
        self.assertTrue(np.isfinite(cash.loc["TEST1_2024","median_cash_prediction"]))
        gates.loc[candidates.index,"asset_turnover"]=False
        _,_,_,_,ranked,_,cash=application_score(reference,candidates,gates)
        self.assertEqual(len(ranked),2)
        self.assertFalse(cash.ridge_input_eligible.any())
        self.assertTrue(cash.ridge_expected_cash_yield.isna().all())
        self.assertTrue(cash.median_cash_prediction.notna().all())
        with self.assertRaisesRegex(ValueError,"boundary"):
            application_score(reference,candidates.assign(fy_end_year=2022),gates)

    def test_independent_rank_agreement_preserves_ties(self):
        ids=[f"T{i}" for i in range(6)]
        primary=pd.DataFrame({"id":ids,"rank":range(1,7),"Tail":[1.,1.,.8,.7,.6,.5]})
        primary=primary.assign(**{f"top_{k}":primary["rank"].le(k) for k in (5,10,20,50)})
        ml=pd.DataFrame({"if_anomaly_score":[1.,.8,.7,.6,.5,2.]},index=pd.Index(ids,name="id"))
        secondary=rank_isolation(ml)
        rows,summary=agreement(primary,secondary)
        self.assertEqual(rows.id.tolist(),ids)
        self.assertEqual(rows["rank"].tolist(),list(range(1,7)))
        self.assertEqual(rows.Tail.tolist(),primary.Tail.tolist())
        self.assertEqual(summary.loc[summary.budget.eq(5),"both"].iloc[0],4)


class FrozenApplicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix="forensiq-ml-test-")
        cls.addClassCleanup(cls.temp.cleanup)
        cls.output=generate(output=cls.temp.name)
        cls.summary=json.loads((cls.output/"validation_summary.json").read_text())

    def read(self,name):
        return duckdb.read_parquet(str(self.output/(name+".parquet"))).df()

    def test_complete_application_population_and_primary_rank(self):
        data=self.read("integrated_analytical_dataset")
        queue=self.read("integrated_primary_queue")
        previous=duckdb.read_parquet(str(project_root()/"analytics/phase_1c1/ranked_investigation_candidates.parquet")).df()
        fields=["id","rank","Tail","tie_count","tie_start_rank","top_5","top_10","top_20","top_50"]
        pd.testing.assert_frame_equal(queue[fields],previous[fields],check_dtype=False)
        self.assertEqual(len(data),1082)
        schema=json.loads((self.output/"output_schema.json").read_text())
        self.assertEqual(schema["integrated_analytical_dataset.parquet"]["rows"],len(data))
        self.assertEqual(schema["integrated_analytical_dataset.parquet"]["application_unique_key"],["id"])
        self.assertEqual(data.population_status.value_counts().to_dict(),{"scored_candidate":617,"reference_only":412,"quality_withheld":53})
        self.assertFalse(data.id.duplicated().any())
        withheld=data.loc[data.population_status.ne("scored_candidate")]
        self.assertTrue(withheld.if_anomaly_score.isna().all())
        self.assertTrue(withheld.ridge_expected_cash_yield.isna().all())
        self.assertEqual(queue.if_anomaly_score.count(),617)
        eligible=queue.ridge_prediction_eligible
        self.assertEqual(eligible.sum(),601)
        self.assertTrue(queue.loc[~eligible,"ridge_expected_cash_yield"].isna().all())
        self.assertTrue(queue.loc[~eligible,"ridge_weak_cash_score"].isna().all())
        np.testing.assert_allclose(queue.loc[eligible,"ridge_cash_residual"],
                                   queue.loc[eligible,"ocf_assets"]-queue.loc[eligible,"ridge_expected_cash_yield"])
        self.assertEqual(queue.median_cash_prediction.count(),617)

    def test_working_capital_restrictions_and_archive_replay(self):
        working=self.read("working_capital_context")
        self.assertEqual(len(working),15)
        self.assertEqual(working.tr_gap.count(),9)
        self.assertEqual(working.stock_gap.count(),12)
        self.assertEqual(working.both_working_capital_gaps_eligible.sum(),6)
        self.assertEqual((working.both_working_capital_gaps_eligible&working.core_eligible).sum(),5)
        self.assertEqual(self.summary["archived_matches"],11991)
        self.assertEqual(self.summary["archived_mismatches"],0)
        self.assertTrue(self.summary["model_reload_predictions_identical"])
        archive=self.read("historical_model_comparison")
        self.assertTrue({"Tail","MAD","Zmax","IF_signed","RidgePlus_cash","LOF15_log","PCA_log","SVM1_standard"}<=set(archive.model))
        self.assertTrue(archive.evaluation_kind.eq("historical_synthetic_trial_aggregate").all())
        trials=self.read("historical_synthetic_trials")
        self.assertTrue({"config","scenario","level","trial","part","design","ap","auc"}<=set(trials.columns))
        self.assertTrue(trials.evaluation_kind.eq("historical_synthetic_scenario_trial").all())

    def test_local_model_artifact_metadata_and_reloaded_predictions(self):
        info=json.loads((self.output/"model_metadata.json").read_text())
        self.assertEqual({r["model_id"] for r in info},{"IF_signed","RidgePlus_cash"})
        membership=self.read("model_training_membership")
        self.assertTrue(membership.fy_end_year.between(2018,2022).all())
        self.assertEqual(len(membership),412)
        for row in info:
            self.assertEqual(row["training_observations"],412)
            self.assertEqual(row["artifact_sha256"],sha256(self.output/"models"/row["artifact"]))
            self.assertEqual(row["reference_id"],self.summary["reference_id"])


if __name__=="__main__":
    unittest.main()
