"""Current trade receivables only. No silent additions of missing values."""
from verify import *
def correct():
 data=read(O/'financial_cell_comparisons.csv')
 bad=data[(data.result=='confirmed extraction error') & data.count_once].copy()
 assert set(bad.cell)=={'ASTRAMICRO_2025_trade_receivables','ASTRAMICRO_2026_trade_receivables'}
 bad['version']='C3_TR_v1'
 bad['previous_policy']='eligible from 0A.1; wrong maturity bucket'
 bad['new_policy']='issuer current bucket; preserve later and edition warnings; prior dash excluded'
 bad['old_days']=bad.id.map(x.receivable_days)
 bad['new_days']=365*bad.normalized_crore/bad.id.map(corrected.revenue_from_operations)
 save(bad,'correction_ledger')
 y=x.copy()
 sensitivity=[]
 for t in ['ASTRAMICRO_2025','ASTRAMICRO_2026']:
  amount=bad.set_index('id').loc[t,'normalized_crore']
  sales=corrected.loc[t,'revenue_from_operations']
  values=dict(receivable_days=365*amount/sales,receivables_assets=amount/corrected.loc[t,'total_assets'])
  if t.endswith('2026'):
   growth=amount/bad.set_index('id').loc['ASTRAMICRO_2025','normalized_crore']-1
   values.update(receivables_growth=growth,tr_gap=growth-x.loc[t,'sales_growth'],days_change=values['receivable_days']-y.loc['ASTRAMICRO_2025','receivable_days'])
  for k,v in values.items():
   sensitivity.append(dict(id=t,feature=k,before=x.loc[t,k],after=v,effect='newly calculable' if pd.isna(x.loc[t,k]) else 'revised',core_change=False))
   y.loc[t,k]=v
 y['TR_override']=y.index.isin(bad.id)
 save(y.reset_index(),'extended_C3_TR_v1',D)
 save(sensitivity,'correction_sensitivity')
 # Only FY26 has two eligible years of receivables and inventory. Keep this out-of-panel scenario separate.
 p=read(C/'datasets/F5.csv')
 tr=p[p.time=='train'];te=p[p.time=='test']
 fs=read(C/'results/feature_configurations.csv').set_index('config').loc['F5','included'].split()
 sign=np.array([-1 if f=='ocf_assets' else 1 for f in fs])
 def score(a):
  return np.maximum(0,((a[fs]-tr[fs].mean())/tr[fs].std(ddof=1))*sign).max(axis=1)
 base=score(te)
 r=read(C/'results/real_anomaly_rankings.csv').query("config=='F5' and model=='Zmax' and design=='time'").set_index('id')
 np.testing.assert_allclose(base,r.loc[te.id,'score'],atol=1e-9)
 t='ASTRAMICRO_2026'
 assert t not in p.id.values and y.loc[t,fs].notna().all()
 s=score(y.loc[[t]]).iloc[0]
 save([dict(id=t,panel='F5 provisional only',method='Archived training moments Zmax',old_status='outside panel, no score',score=s,rank_if_added=1+int((base>s).sum()),total=len(base)+1,warning='Unscreened sensitivity only. No refit or formal admission.')],'targeted_rescore')
 print(pd.DataFrame(sensitivity).to_string(index=False),s,1+int((base>s).sum()))
if __name__=='__main__':correct()
