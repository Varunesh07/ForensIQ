import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from models import *
from history import histories
from analyze import load
from sklearn.metrics import average_precision_score,roc_auc_score
class Research(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.x,cls.old=datasets()
  cls.tr=cls.x.query("time=='train'")
  cls.test=cls.x.query("time=='test'")
  cls.z=simulate(cls.test,'test')
  cls.mc=load('model_comparison')
 def test_input_hashes(self):
  for r in read(R/'prior_sources.csv').itertuples():self.assertEqual(sha(R.parent/r.file),r.sha256)
  for p in [B/'matrix.csv',B/'B5_PAT_v1.csv',C/'extended.csv']:
   self.assertEqual(sha(p),sha(D/p.name))
 def test_ids(self):
  self.assertEqual(len(set(self.x.id)),1082)
  self.assertEqual(self.x.symbol.nunique(),335)
  self.assertEqual(set(self.x.basis),{'standalone'})
 def test_formulas(self):
  x=self.x
  np.testing.assert_allclose(x.ROA,x.net_margin*x.asset_turnover,atol=1e-10)
  np.testing.assert_allclose(x.accruals,(x[P]-x[CFO])*2/(x[A]+x.prev_assets),atol=1e-10)
  self.assertEqual(set(x.id[x.phase0b_pat_change]),{'ITC_2025','ITC_2026'})
 def test_matched(self):
  for n,fs in sets.items():
   a=read(D/(n+'.csv'));b=read(D/(n+'_matched.csv'))
   self.assertTrue(a[b.columns].equals(b))
   self.assertTrue(np.isfinite(a[fs]).all().all())
  t=load('sensitivity_trials').query("config!='F1'")
  for k in ['positives','controls']:
   self.assertEqual(t.groupby(['design','config','model','scenario','level','trial'])[k].nunique().max(),1)
 def test_time(self):
  self.assertEqual(self.x.groupby('time').size().to_dict(),dict(test=519,valid=131,train=432))
  self.assertEqual(self.tr[Y].max(),2022)
  self.assertTrue(self.x.query("time=='valid'")[Y].eq(2023).all())
  self.assertGreaterEqual(self.test[Y].min(),2024)
 def test_group(self):
  self.assertEqual(self.x.groupby('symbol').firm.nunique().max(),1)
  self.assertEqual(self.x.groupby('firm').size().to_dict(),dict(test=260,valid=167,train=655))
 def test_preprocess(self):
  v=self.test.copy()
  for mode in ['standard','robust','percentile','log','signed','winsor','peer']:
   old=transform(self.tr,v,core,mode)[0]
   t=v.copy();t.loc[t.index[1:],core]=9e7
   np.testing.assert_allclose(old,transform(self.tr,t,core,mode)[0])
 def test_no_target_predictors(self):
  for r in load('regression_results').itertuples():
   allowed={'sales_growth'} if r.target!='ocf_assets' else {'sales_growth','asset_growth','net_margin','asset_turnover'}
   self.assertTrue(set(r.predictors.split())<=allowed)
 def test_history(self):
  h=load('deterioration_analysis')
  for r in h.dropna(subset=['previous_id']).itertuples():self.assertEqual(r.previous_id,r.symbol+'_'+str(r.year-1))
  self.assertFalse(h.loc[h.prior_consecutive<3,'cash_prior_slope'].notna().any())
  t=self.x.iloc[:20].copy()
  a=histories(t)[0];t.loc[t[Y]==t[Y].max(),'ocf_assets']=500
  b=histories(t)[0]
  pd.testing.assert_frame_equal(a[a.year<t[Y].max()],b[b.year<t[Y].max()])
 def test_perturbations(self):
  z=self.z
  np.testing.assert_allclose(z.accruals,z.ROA-z.ocf_margin*z.asset_turnover,atol=1e-10)
  a=read(D/'original_interventions.csv')
  a=a[a.scenario.isin(scenarios[:6])]
  b=read(B/'synthetic_inputs.csv')
  self.assertEqual(a.id.tolist(),b.id.tolist())
  np.testing.assert_allclose(a[[P,S,A,CFO,'prev_sales','prev_assets']],b[[P,S,A,CFO,'prev_sales','prev_assets']])
  for name,f in [('inventory','stock_gap'),('receivables','tr_gap'),('liquidity','current_ratio')]:
   panel='F3' if name=='liquidity' else 'F5'
   ids=read(D/(panel+'.csv')).id
   v=z[(z.scenario==name)&z.id.isin(ids)]
   delta=v[f]-v.id.map(self.x.set_index('id')[f])
   self.assertTrue((delta<0).all() if panel=='F3' else (delta>0).all())
 def test_metrics(self):
  s=np.array([1.,2,3,2,2,4]);y=np.array([0,0,0,1,1,1])
  m=metrics(s,3,2)
  self.assertAlmostEqual(m['auc'],roc_auc_score(y,s))
  self.assertAlmostEqual(m['ap'],average_precision_score(y,s))
  self.assertAlmostEqual(m['p5'],.6)
 def test_determinism(self):
  pd.testing.assert_frame_equal(self.z,simulate(self.test,'test'))
  a=ml(self.tr,self.test,core,'IF_signed')[0]
  np.testing.assert_allclose(a,ml(self.tr,self.test,core,'IF_signed')[0])
 def test_archived_performance(self):
  t=self.mc.query("design=='time' and config=='F0' and part=='test'").set_index('model')
  for k,ap in dict(IF_signed=.207,Huber_cash=.196,MAD=.218,Zmean=.229).items():self.assertAlmostEqual(t.loc[k,'ap'],ap,places=3)
 def test_validation(self):
  for design in ['time','firm']:
   v=load('validation_selection').query("design==@design and config=='F1'")
   for prefix in ['LOF','SVM']:
    s=v[v.model.str.startswith(prefix)]
    self.assertGreater(len(s),1)
    self.assertEqual(s[s.retained].validation_ap.item(),s.validation_ap.max())
  u=self.mc.pivot(index=['config','design','model'],columns='part',values='cut').dropna()
  np.testing.assert_allclose(u.test,u.valid)
 def test_outputs(self):
  t=load('real_anomaly_rankings')
  self.assertEqual(t.groupby(['design','config','model']).apply(lambda a:(a['rank']<=20).sum()).min(),20)
  self.assertTrue(self.mc[['ap','auc','f1']].apply(lambda a:a.between(0,1).all()).all())
  self.assertEqual(len(json.loads((O/'example_explanations.json').read_text())),len(load('phase_0c3_candidate_cases')))
  for r in load('output_hashes').itertuples():self.assertEqual(sha(R/r.file),r.sha256)
 def test_persistence_support(self):
  a=load('persistence_comparison')
  b=load('persistence_trials')
  self.assertEqual(len(a),54)
  self.assertEqual(a.n.unique().tolist(),[233])
  for k,j in [('current_cash','current'),('persistent_cash','both_years')]:
   np.testing.assert_allclose(a[a.model==k].ap,b[b.model==j].ap)
 def test_budget_and_cases(self):
  a=load('fixed_capacity')
  self.assertTrue(a[['combined_recall','single_recall']].apply(lambda v:v.between(0,1).all()).all())
  cases=load('phase_0c3_candidate_cases')
  self.assertTrue(cases.symbol.is_unique)
  self.assertTrue(set(cases.id)<=set(self.test.id))
  self.assertTrue(cases.status_0c3.str.startswith('Awaiting').all())
 def test_completeness(self):
  for t in load('feature_configurations').itertuples():
   p=read(D/(t.config+'.csv'))
   self.assertEqual(len(p),t.n)
   self.assertEqual(p.symbol.nunique(),t.firms)
  scores=load('panel_explanations')
  for (n,k),g in scores.groupby(['config','model']):
   self.assertEqual(g.groupby('id').size().unique().tolist(),[len(sets[n])])
if __name__=='__main__':unittest.main(verbosity=2)

