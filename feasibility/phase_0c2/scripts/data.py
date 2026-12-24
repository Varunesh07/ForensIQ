from pathlib import Path
import pandas as pd, numpy as np, hashlib, json, sys, time, shutil
R=Path(__file__).resolve().parents[1]
B=R.parent/'phase_0b'
C=R.parent/'phase_0c1/results'
D=R/'datasets'
O=R/'results'
Y='fy_end_year'
seed=19027
core='sales_growth net_margin asset_growth ocf_assets accruals'.split()
panels=['liquidity','capital','working_capital']
sets=dict(F0=core,F1=core,F2=core+['asset_turnover','finance_cost_sales'],
 F3=core+['current_ratio'],F4=core+['equity_assets'],F5=core+['tr_gap','stock_gap'])
sets['F6']=sets['F2']+['ROA','ocf_margin']
why=['Archived control','PAT sensitivity','Efficiency and financing burden','Short-term cover','Equity funding mix','Balance growth beyond sales','Double-count profitability and cash as stress test']
def read(p):return pd.read_csv(p,keep_default_na=False,na_values=[''])
def save(df,n):pd.DataFrame(df).to_csv(O/(n+'.csv'),index=False)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def datasets():
 x=read(D/'extended.csv')
 assert x.id.is_unique and x.basis.eq('standalone').all() and (x.id==x.symbol+'_'+x[Y].astype(str)).all()
 b=read(D/'B5_PAT_v1.csv')
 m=read(D/'matrix.csv')
 assert x.id.equals(m.id) and x.id.equals(b.id)
 np.testing.assert_allclose(x[core],b[core],atol=1e-10)
 cells=read(C/'input_cells.csv').pivot(index=['symbol','year'],columns='field',values='phase0a1_value')
 cells.index.names=['symbol',Y]
 lag=cells[['inventories','trade_receivables']].reset_index()
 lag[Y]+=1
 x=x.join(cells,on=['symbol',Y]).merge(lag.rename(columns=lambda n:'prev_'+n if n in cells else n),how='left',on=['symbol',Y],validate='1:1')
 for k in ['profit_for_year','prev_assets','prev_sales']:x[k]=b[k]
 p=read(B/'evaluation_splits.csv').query("panel=='B5'").pivot(index='id',columns='design',values='partition')
 x=x.join(p,on='id')
 assert x.groupby('symbol').firm.nunique().max()==1 and (x.time==np.select([x[Y]<=2022,x[Y]==2023],['train','valid'],'test')).all()
 return x,m
def prepare():
 import importlib.metadata as meta
 for p in [B/'manifest.csv',C/'manifest.csv',C/'inputs.csv']:
  for t in read(p).to_dict('records'):
   path=(R.parent/t['path'] if p.name=='inputs.csv' else p.parent/t.get('path',t.get('file')))
   assert sha(path)==t['sha256'],path
 src=[B/n for n in ['matrix.csv','B5_PAT_v1.csv','model_comparison.csv','evaluation_splits.csv','synthetic_inputs.csv','scripts/models.py','summary.json','PHASE_0B_REPORT.md','manifest.csv']]+list(C.glob('*.csv'))+[C.parent/n for n in ['CHECKPOINT.md','recover.py','verify.py']]
 pd.DataFrame([dict(file=p.relative_to(R.parent).as_posix(),sha256=sha(p)) for p in src]).to_csv(R/'prior_sources.csv',index=False)
 for n in ['matrix','B5_PAT_v1','extended']+panels+[n+'_screened' for n in panels]:
  shutil.copyfile((B if n in ['matrix','B5_PAT_v1'] else C)/(n+'.csv'),D/(n+'.csv'))
 (R/'requirements.txt').write_text('# Python '+sys.version.split()[0]+'\n'+''.join(k+'=='+meta.version(k)+'\n' for k in ['numpy','pandas','scipy','scikit-learn','matplotlib','threadpoolctl']))
 x,m=datasets()
 assert set(x.id[~np.isclose(x.profit_for_year,m.profit_for_year)])=={'ITC_2025','ITC_2026'}
 q=read(C/'feature_checks.csv')
 assert len(q)==28132 and not q.duplicated(['id','feature']).any()
 dic=read(C/'dictionary.csv')
 cols=dic.feature.tolist()
 groups='growth profitability profitability profitability liquidity cash_generation earnings_quality working_capital working_capital earnings_quality growth working_capital cash_generation working_capital working_capital cash_generation working_capital operating_efficiency capital_structure liquidity liquidity profitability financial_cost_burden operating_efficiency working_capital working_capital'.split()
 dic['dimension']=groups
 dic['in_sets']=[','.join(n for n,fs in sets.items() if k in fs) for k in cols]
 dic['decision']=np.where(dic.in_sets.eq(''),'context only: overlap or limited evidence','candidate only')
 dic=dic.merge(read(C/'coverage.csv'),on='feature')
 save(dic,'feature_selection')
 tr=x[x.time=='train'][cols]
 pairs=[]
 for method in ['pearson','spearman']:
  corr=tr.corr(method,min_periods=15)
  for i,k in enumerate(cols):
   for j in range(i):
    l=cols[j]
    def inputs(h):
     a=dic.iloc[h]
     return set(a.current.split())|{'lag_'+z for z in str(a.prior).split() if z!='nan'}
    pairs.append(dict(method=method,left=k,right=l,r=corr.loc[k,l],n=len(tr[[k,l]].dropna()),shared=' '.join(sorted(inputs(i)&inputs(j))),high=abs(corr.loc[k,l])>=.8))
 save(pairs,'correlation_matrix')
 deps=[]
 for name,fs in sets.items():
  z=tr[fs].dropna()
  z=(z-z.mean())/z.std()
  for k in fs:
   h=z.drop(columns=k).values
   e=z[k]-h@np.linalg.lstsq(h,z[k],rcond=None)[0]
   deps.append(dict(config=name,feature=k,n=len(z),VIF=1/e.var() if e.var()>1e-12 else np.inf))
 save(deps,'feature_dependency_analysis')
 plans=[]; splits=[]
 for i,(n,fs) in enumerate(sets.items()):
  mask=x[fs].notna().all(axis=1)
  if n in ['F3','F4','F5']:mask &=x.id.isin(read(D/(panels[i-3]+'.csv')).id)
  z=x[mask].copy()
  if n=='F0':
   for k in core+['profit_for_year']:z[k]=m.loc[mask,k]
  flags=q[q.feature.isin(fs)]
  clean=~z.id.isin(flags[flags.small_base|flags.input_future|flags.scope_review].id)
  if n in ['F3','F4','F5']:clean &=z.id.isin(read(D/(panels[i-3]+'_screened.csv')).id)
  z['screened']=clean
  use=['id','symbol',Y,'basis','industry','time','firm','screened','later','review_scope']
  for label,features in [(n,fs),(n+'_matched',core)]:
   z[use+features].to_csv(D/(label+'.csv'),index=False)
  plans.append(dict(config=n,included=' '.join(fs),excluded=' '.join(k for k in cols if k not in fs),reason=why[i],n=len(z),firms=z.symbol.nunique(),missing_rows=(~x[fs].notna().all(axis=1)).sum(),screened=clean.sum(),version='original' if n=='F0' else 'PAT_v1',limitations='see feature_selection by input; retrospective only'))
  splits.append(z[use].assign(config=n))
 save(plans,'feature_configurations')
 save(pd.concat(splits),'evaluation_splits')
 save(pd.concat(splits).melt(id_vars=['config','symbol','id'],value_vars=['time','firm']).groupby(['config','variable','value']).agg(rows=('id','size'),companies=('symbol','nunique')).reset_index(),'dataset_configurations')
 print(pd.DataFrame(plans)[['config','n','firms','screened']])
if __name__=='__main__':prepare()
