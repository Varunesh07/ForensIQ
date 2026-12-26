import unittest
import numpy as np
import pandas as pd

from analytics.config import project_root
from analytics.data_catalog import CORE
from analytics.statistics.scoring import (
    describe, empirical, select_reference, score_reference, rank_candidates, review_queue,
)
from analytics.statistics.historical import historical_indicators
from analytics.statistics.pipeline import load_feature_outputs, quality_queue
from analytics.statistics.replay import historical_replay, historical_indicator_replay


def frame(values, year, *, industry="test industry", prefix="T"):
    return pd.DataFrame([dict(id=f"{prefix}{i}_{year}", symbol=f"{prefix}{i}", fy_end_year=year,
                              basis="standalone", industry=industry, core_eligible=True,
                              **{f: value for f in CORE}) for i,value in enumerate(values)])


class StatisticalTests(unittest.TestCase):
    def test_directional_z_mad_iqr_and_two_sided(self):
        train=frame([1.,2.,3.,4.],2022)
        target=frame([5.,0.],2024,prefix="X")
        scores, d=score_reference(train,target,reference_id="test")
        a=d.query("id == 'X0_2024' and feature == 'sales_growth'").iloc[0]
        self.assertAlmostEqual(a.reference_mean,2.5)
        self.assertAlmostEqual(a.reference_sd,np.std([1.,2.,3.,4.],ddof=1))
        self.assertAlmostEqual(a.z,2.5/np.std([1.,2.,3.,4.],ddof=1))
        self.assertAlmostEqual(a.mad_z,2.5/1.4826)
        self.assertAlmostEqual(a.iqr_deviation,1.75/1.5)
        row=scores.set_index("id").loc["X0_2024"]
        self.assertAlmostEqual(row.Zmax,a.z)
        self.assertAlmostEqual(row.Zmean,4*a.z/5)
        self.assertAlmostEqual(row.Ztwo,abs(a.z))
        self.assertAlmostEqual(row.Zopposite,a.z)
        low=d.query("id == 'X1_2024' and feature == 'ocf_assets'").iloc[0]
        self.assertGreater(low.z_directional,0)
        self.assertLess(low.z,0)
        self.assertAlmostEqual(row.Tail,.8)

    def test_empirical_ties_and_extremes(self):
        self.assertEqual(empirical(2.,[1.,2.,2.,3.]),(0.0,1,3))
        self.assertAlmostEqual(empirical(4.,[1.,2.,2.,3.])[0],.8)
        self.assertAlmostEqual(empirical(0.,[1.,2.,2.,3.])[0],-.8)
        self.assertTrue(np.isnan(empirical(np.nan,[1.,2.])[0]))
        self.assertTrue(np.isnan(empirical(2.,[1.])[0]))
        train=frame([1.,2.,2.,3.],2022)
        scores,d=score_reference(train,frame([5.,6.,2.],2024,prefix="X"),reference_id="t")
        ranked=rank_candidates(scores.sample(frac=1,random_state=3))
        self.assertEqual(ranked.id.tolist(),["X0_2024","X1_2024","X2_2024"])
        self.assertEqual(ranked.tie_count.tolist(),[2,2,1])
        self.assertEqual(ranked.tie_start_rank.tolist(),[1,1,3])
        self.assertTrue(d.query("id == 'X0_2024'").out_of_range.all())
        self.assertEqual(review_queue(scores, 5).id.tolist(), ranked.id.tolist())
        with self.assertRaises(ValueError):
            review_queue(scores, 7)

    def test_degenerate_reference_and_mad_fallback(self):
        d=describe([0.,0.,0.,10.])
        self.assertEqual(d["mad"],0)
        self.assertAlmostEqual(d["mad_scale"],2.5/1.349)
        d=describe([1.,1.,1.])
        self.assertTrue(np.isnan(d["sd"]))
        self.assertTrue(np.isnan(d["mad_scale"]))
        self.assertTrue(np.isnan(d["iqr_scale"]))
        self.assertTrue(np.isnan(describe([1.,np.nan,np.inf])["sd"]))
        s,v=score_reference(frame([1.,1.,1.],2022),frame([2.],2023,prefix="X"),reference_id="t")
        self.assertTrue(pd.isna(s.Zmax.iloc[0]))
        self.assertTrue(pd.isna(s.MAD.iloc[0]))
        self.assertTrue(v.sd_degenerate.all())
        self.assertAlmostEqual(s.Tail.iloc[0],.75)

    def test_missing_values_and_reference_isolation(self):
        train=frame([1.,2.,np.inf],2022)
        test=frame([2.,3.,np.nan],2024,prefix="X")
        data=pd.concat([train,test],ignore_index=True)
        reference, targets=select_reference(data)
        self.assertEqual(len(reference),2)
        self.assertEqual(len(targets),2)
        scores,_=score_reference(reference,test,reference_id="t")
        self.assertTrue(pd.isna(scores.loc[scores.id.eq("X2_2024"),"Tail"]).all())
        with self.assertRaises(ValueError):
            select_reference(frame([1.],2022))
        with self.assertRaises(ValueError):
            score_reference(test,reference,reference_id="bad")
        with self.assertRaises(ValueError):
            score_reference(reference,reference,reference_id="bad")
        with self.assertRaises(ValueError):
            select_reference(pd.concat([reference,reference]))
        test.loc[test.index[0],"core_eligible"]=False
        _, targets=select_reference(pd.concat([reference,test]))
        self.assertEqual(targets.id.tolist(),["X1_2024"])

    def test_peer_minimums_pooled_fallback_and_degeneracy(self):
        rows=[]
        for i in range(25):
            symbol=f"A{i%8}"
            year=2018+i//8
            rows.append(dict(id=f"{symbol}_{year}",symbol=symbol,fy_end_year=year,basis="standalone",
                             industry="A",core_eligible=True,**{f:float(i) for f in CORE}))
        train=pd.concat([pd.DataFrame(rows),frame([5.,6.,7.],2022,industry="B",prefix="B")],ignore_index=True)
        target=pd.concat([frame([15.],2024,industry="A",prefix="X"),frame([15.],2024,industry="B",prefix="Y")])
        _,d=score_reference(train,target,reference_id="t")
        a=d.query("id=='X0_2024'")
        b=d.query("id=='Y0_2024'")
        self.assertTrue(a.peer_reference.eq("industry:A").all())
        self.assertTrue(a.peer_reference_n.eq(25).all())
        self.assertTrue(a.peer_reference_companies.eq(8).all())
        self.assertTrue(b.peer_reference.eq("pooled").all())
        self.assertTrue(b.peer_reference_n.eq(28).all())
        self.assertTrue(b.peer_fallback_reason.eq("insufficient_industry_support").all())
        for f in CORE:
            train.loc[train.industry.eq("A"),f]=1.
        _,degenerate=score_reference(train,target,reference_id="t")
        a=degenerate.query("id=='X0_2024'")
        self.assertTrue(a.peer_reference.eq("pooled").all())
        self.assertTrue(a.peer_fallback_reason.str.startswith("degenerate").all())

    def test_held_out_changes_do_not_change_reference_or_other_scores(self):
        train=frame([1.,2.,3.,4.],2022)
        target=frame([2.,3.],2024,prefix="X")
        original, detail=score_reference(train,target,reference_id="t")
        changed=target.copy()
        changed.loc[changed.id.eq("X1_2024"),list(CORE)]=1e8
        rerun, revised_detail=score_reference(train,changed,reference_id="t")
        pd.testing.assert_frame_equal(original.query("id=='X0_2024'"),rerun.query("id=='X0_2024'"))
        pd.testing.assert_frame_equal(detail.query("id=='X0_2024'"),revised_detail.query("id=='X0_2024'"))


class HistoricalTests(unittest.TestCase):
    def test_consecutive_past_only_and_quality_break(self):
        years=[2018,2019,2020,2021,2023,2024]
        cash=[-.1,-.2,-.3,-.4,1.,2.]
        rows=[]
        for year,value in zip(years,cash):
            rows.append(dict(id=f"TEST_{year}",symbol="TEST",basis="standalone",fy_end_year=year,
                             industry="test",core_eligible=year!=2024,
                             sales_growth=.1,net_margin=.2+value,asset_growth=.05,ocf_assets=value,accruals=.1,
                             asset_turnover=1.+value,current_ratio=2.))
        data=pd.DataFrame(rows)
        masks=data[["id",*CORE,"asset_turnover","current_ratio"]].melt(id_vars="id",var_name="feature",value_name="value")
        masks["eligible"]=True
        a=historical_indicators(data,masks).set_index("id")
        self.assertEqual(a.loc["TEST_2021","prior_consecutive"],3)
        self.assertAlmostEqual(a.loc["TEST_2021","cash_prior_median"],-.2)
        self.assertAlmostEqual(a.loc["TEST_2021","cash_prior_slope"],-.1)
        self.assertAlmostEqual(a.loc["TEST_2021","cash_prior_ewma"],-.225)
        self.assertEqual(a.loc["TEST_2021","cash_declines"],3)
        self.assertTrue(a.loc["TEST_2021","repeated_negative_cash"])
        self.assertTrue(a.loc["TEST_2021","repeat_positive_accruals"])
        self.assertEqual(a.loc["TEST_2023","prior_consecutive"],0)
        self.assertEqual(a.loc["TEST_2024","history_status"],"quality_or_scope_withheld")
        data.loc[data.fy_end_year.eq(2023),"ocf_assets"]=999.
        b=historical_indicators(data,masks).set_index("id")
        pd.testing.assert_series_equal(a.loc["TEST_2021"],b.loc["TEST_2021"])


class FrozenReplayTests(unittest.TestCase):
    def test_all_seven_historical_scores_rankings_and_details(self):
        report=historical_replay(project_root())
        self.assertEqual(len(report),7)
        self.assertEqual(report.score_matches.sum(),3633)
        self.assertEqual(report.ordinal_rank_matches.sum(),3633)
        self.assertEqual(report.feature_deviation_matches.sum(),18165)
        self.assertEqual(report.score_mismatches.sum(),0)
        self.assertEqual(report.feature_deviation_mismatches.sum(),0)
        self.assertEqual(report.reference_detail_matches.sum(),18165)
        self.assertEqual(report.reference_detail_mismatches.sum(),0)
        self.assertEqual(report.rank_order_inversions_excluding_tolerance_ties.sum(),0)

    def test_historical_indicator_benchmark(self):
        report=historical_indicator_replay(project_root())
        self.assertEqual(len(report),14)
        self.assertEqual(report.mismatches.sum(),0)
        self.assertGreater(report.matches.sum(),6000)

    def test_application_reference_and_quality_gates(self):
        core,extended,eligibility,provenance,summary=load_feature_outputs(project_root())
        train,targets=select_reference(core)
        self.assertEqual(len(train),412)
        self.assertEqual(len(targets),617)
        self.assertLessEqual(train.fy_end_year.max(),2022)
        self.assertGreater(targets.fy_end_year.min(),2022)
        scores,details=score_reference(train,targets,reference_id="test")
        withheld,_,_=quality_queue(extended,eligibility,provenance,train,scores)
        self.assertEqual(len(withheld),53)
        self.assertTrue(withheld.withholding_reason.eq("core_quality_gate").all())
        self.assertFalse(set(withheld.id)&set(scores.id))
        self.assertEqual(len(details),617*5)
        rank=rank_candidates(scores)
        self.assertEqual(len(rank),617)
        for budget in (5,10,20,50):
            self.assertEqual(int(rank[f"top_{budget}"].sum()),budget)
        self.assertEqual(rank.id.tolist(),rank_candidates(scores.sample(frac=1,random_state=8)).id.tolist())


if __name__ == "__main__":
    unittest.main()
