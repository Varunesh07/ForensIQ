from pathlib import Path
import sys,unittest,hashlib,urllib.parse
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from verify import *
import pymupdf
class Validation(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.docs=read(O/'evidence_manifest.csv').set_index('key')
  cls.comp=read(O/'financial_cell_comparisons.csv')
  cls.ext=read(D/'extended_C3_TR_v1.csv').set_index('id')
  cls.inv=read(O/'real_case_investigations.csv').set_index('id')
  cls.gates=read(D/'feature_eligibility.csv').set_index('id')
 def test_prior_integrity(self):
  for t in read(R/'prior_sources.csv').itertuples():self.assertEqual(sha(F.parent/t.file),t.sha256,t.file)
 def test_snapshot_identity(self):
  self.assertNotEqual(sha(B/'matrix.csv'),sha(B/'B5_PAT_v1.csv'))
  for a in [original,corrected,x,self.ext]:
   self.assertEqual(len(a),1082)
   self.assertTrue(a.index.is_unique and a.basis.eq('standalone').all())
   self.assertEqual(a.symbol.nunique(),335)
   self.assertListEqual(list(a.index),list(a.symbol+'_'+a.fy_end_year.astype(str)))
 def test_document_references(self):
  self.assertTrue(self.docs.index.is_unique)
  self.assertEqual(set(self.docs.index),set(self.comp.key))
  for k,t in self.docs.iterrows():
   u=urllib.parse.urlparse(t.url)
   self.assertIn(u.scheme,['http','https'])
   self.assertTrue(u.hostname)
   self.assertEqual(t.transcript_hash,sha(E/('editions.csv' if k in editions.key.values else 'readings.txt')))
   if pd.isna(t.path):
    self.assertIn(k,web)
    self.assertTrue(pd.isna(t.sha256))
    continue
   p=F/t.path
   self.assertEqual(sha(p),t.sha256)
   with pymupdf.open(p) as pdf:
    self.assertTrue(all(0<page<=len(pdf) for page in self.comp[self.comp.key==k].page))
 def test_deduplication(self):
  d=self.comp[self.comp.count_once]
  self.assertEqual(d.cell.nunique(),self.comp.cell.nunique())
  self.assertTrue(d.cell.is_unique)
  self.assertFalse(set(d[d.edition=='comparative'].cell)&set(self.comp[self.comp.edition=='own'].cell))
  self.assertEqual(len(d),253)
 def test_units(self):
  for u,v in [('rupee','10000000'),('lakh','100'),('million','10'),('crore','1')]:
   self.assertEqual(normalize(v,u)[0],1.)
  self.assertAlmostEqual(normalize('-154.10','lakh')[0],-1.541)
  self.assertAlmostEqual(normalize('154.10','lakh')[1],.00005)
  self.assertRaises(KeyError,normalize,'2','unknown')
 def test_comparison(self):
  a=self.comp
  self.assertTrue((a.currency=='INR').all() and (a.basis=='standalone').all())
  np.testing.assert_allclose(a.printed/a.unit.map(dict(lakh=100,million=10,crore=1)),a.normalized_crore,atol=1e-8)
  np.testing.assert_allclose(abs(a.F1_or_0C1_crore-a.normalized_crore),a.abs_difference,atol=1e-8)
  self.assertTrue((a.result.eq('confirmed match')==(a.abs_difference<=a.tolerance+1e-8)).all())
  self.assertTrue((a.result.eq('absent in dataset')==a.F1_or_0C1_crore.isna()).all())
 def test_provenance(self):
  a=read(O/'correction_ledger.csv')
  self.assertEqual(set(a.key),{'ASTRAMICRO2025','astra'})
  self.assertEqual(set(a.field),{'trade_receivables'})
  self.assertEqual(set(a.id),set(self.ext[self.ext.TR_override].index))
  for t in a.itertuples():
   self.assertAlmostEqual(t.original_crore,cells.loc[(t.symbol,t.fy,t.field),'phase0a1_value'])
   self.assertAlmostEqual(t.new_days,self.ext.loc[t.id,'receivable_days'])
 def test_recalculation(self):
  a=self.ext.loc['ASTRAMICRO_2026']
  self.assertAlmostEqual(a.tr_gap,68692.41/78275.82-115566.75/104423.39)
  self.assertAlmostEqual(a.days_change,365*(68692.41/115566.75-78275.82/104423.39))
  self.assertAlmostEqual(a.receivables_assets,68692.41/196087.14)
  self.assertTrue(pd.isna(self.ext.loc['ASTRAMICRO_2025','tr_gap']))
  self.assertFalse(self.gates.loc['ASTRAMICRO_2026','tr_gap'])
 def test_no_spillover(self):
  unchanged=self.ext[~self.ext.TR_override]
  pd.testing.assert_frame_equal(unchanged[x.columns],x.loc[unchanged.index],check_exact=False)
  for k in 'sales_growth net_margin asset_growth ocf_assets accruals'.split():
   np.testing.assert_allclose(self.ext[k],x[k])
  self.assertTrue(set(self.ext[self.ext.TR_override].index).isdisjoint(read(C/'datasets/F5.csv').id))
 def test_cases(self):
  self.assertEqual(set(self.inv.index),set(cases.index))
  self.assertTrue(self.inv.index.is_unique)
  for k in ['interpretation','limitation','question_1','question_2','source_strength','company','reference','outcome','actual','expected','residual']:
   self.assertFalse(self.inv[k].isna().any(),k)
  np.testing.assert_allclose(self.inv.actual-self.inv.expected,self.inv.residual,atol=1e-8)
  self.assertTrue(self.inv.code.between(1,5).all())
  self.assertTrue(self.inv[self.inv.source_strength=='unavailable'].code.eq(5).all())
  self.assertEqual(read(O/'investigation_category_comparison.csv').total.sum(),18)
 def test_features(self):
  a=read(O/'final_feature_classification.csv')
  self.assertEqual(len(a),26)
  self.assertEqual(set(a.feature),set(read(Q/'dictionary.csv').feature))
  for r in a.itertuples():
   self.assertEqual(self.gates[r.feature].sum(),r.eligible)
   self.assertEqual(x[r.feature].count(),r.available)
  self.assertEqual(len(read(O/'unsupported_features.csv')),7)
 def test_working_capital(self):
  for k in ['tr_gap','stock_gap']:
   ids=set(self.gates[self.gates[k]].index)
   wc=read(O/'working_capital_validation.csv')
   self.assertTrue(ids<=set(wc[(wc.feature==k)&wc.source_supported_example].id))
   self.assertTrue(self.ext.loc[sorted(ids),k].notna().all())
 def test_coverage(self):
  s=js(R/'summary.json')
  self.assertEqual(s['distinct_cells'],sum(s['cell_results'].values()))
  self.assertEqual(sum(s['outcomes'].values()),len(cases))
  self.assertEqual(len(read(O/'source_verification.csv')),27*12)
  self.assertEqual(len(js(O/'example_explanations.json')),6)
  self.assertEqual(s['core_gate_rows'],int(self.gates['sales_growth net_margin asset_growth ocf_assets accruals'.split()].all(axis=1).sum()))
 def test_artifacts(self):
  for n in ['final_alert_categories','final_model_roles','prototype_capability_matrix','remaining_limitations','final_dataset_configurations','correction_sensitivity','targeted_rescore']:
   self.assertFalse(read(O/(n+'.csv')).empty)
  for p in ['outcomes','working_capital']:
   self.assertTrue((R/'figures'/(p+'.png')).read_bytes().startswith(b'\x89PNG'))
  self.assertTrue(all(t['id'] in self.inv.index for t in js(O/'example_explanations.json')))
if __name__=='__main__':unittest.main(verbosity=2)
