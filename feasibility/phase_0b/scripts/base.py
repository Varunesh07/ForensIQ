from pathlib import Path
import pandas as pd,numpy as np,json,hashlib,sys
R=Path(__file__).resolve().parents[1]
P=R.parent/'phase_0a1'
E=R/'evidence'
Y='fy_end_year'
K=['symbol','basis',Y]
F=['sales_growth','net_margin','asset_growth','ocf_assets','accruals']
Q=F+['current_ratio']
V='revenue_from_operations';A='total_assets';N='profit_for_year';C='cfo'
inputs=[V,N,A,C,'prev_sales','prev_assets']
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def save(a,name):pd.DataFrame(a).to_csv(R/(name+'.csv'),index=False)
def dump(x,name): (R/(name+'.json')).write_text(json.dumps(x,indent=2,default=lambda x:x.item()),encoding='utf8')
def ratios(a):
 return pd.DataFrame(dict(sales_growth=a[V]/a.prev_sales-1,net_margin=a[N]/a[V],asset_growth=a[A]/a.prev_assets-1,ocf_assets=a[C]/a[A],accruals=(a[N]-a[C])*2/(a[A]+a.prev_assets)),index=a.index)
sources=dict(B5='fixed_five_B_context',C5='fixed_five_C_context',B6='dataset_B_context',C6='dataset_C_context',A='dataset_A')
def loadsets():
 return {k:pd.read_csv(P/'samples'/(v+'.csv')).assign(id=lambda a:a.symbol+'_'+a[Y].astype(str)).set_index('id',drop=False) for k,v in sources.items()}
def matrix():
 return pd.read_csv(R/'matrix.csv').set_index('id',drop=False)
if __name__=='__main__':
 import zipfile,xml.etree.ElementTree as XML
 files=[R.parent/'reports/PHASE_0A_REPORT.md',P/'PHASE_0A1_REPORT.md',P/'revised_feature_dictionary.md',P/'revised_quality_rules.md',P/'corrections_all.csv']+list((P/'scripts').glob('*.py'))+list((R.parent/'scripts').glob('*.py'))
 doc=R.parents[1]/'ForensIQ_India.docx'
 audit=[(doc.name,sha(doc),len(' '.join(XML.fromstring(zipfile.ZipFile(doc).read('word/document.xml')).itertext())))]
 for f in files:audit.append((str(f.relative_to(R.parents[1])),sha(f),len(f.read_text(encoding='utf-8-sig'))))
 save(pd.DataFrame(audit,columns=['file','sha256','characters']),'prior_sources')
 sets=loadsets()
 rows=[];exc=[]
 for name,a in sets.items():
  fs=F if name.endswith('5') else Q
  assert a.index.is_unique and a.basis.eq('standalone').all() and not a.duplicated(K).any()
  flags=a[[k+'_later' for k in fs]]
  assert flags.isin([True,False]).all().all()
  if name!='A':assert np.isfinite(a[fs]).all().all()
  if name.startswith('C'):assert not flags.any().any()
  for scope in [False,True] if 'review_scope' in a else [False]:
   t=a[~a.review_scope] if scope else a
   rows.append(dict(panel=name,exclude_scope=scope,rows=len(t),firms=t.symbol.nunique(),columns=len(t.columns)-1,complete=t[fs].notna().all(axis=1).sum(),infinite=np.isinf(t[fs]).sum().sum(),basis='standalone',duplicate_keys=t.duplicated(K).sum(),later=t[flags.columns].any(axis=1).sum(),review=t.review_scope.sum() if 'review_scope' in t else None,missing=t[fs].isna().sum().sum(),sha256=sha(P/'samples'/(sources[name]+'.csv'))))
  if 'review_scope' in a:
   for i in a.index[a.review_scope]:exc.append([name,i,'only scope-off experiment'])
  else:
   for i in a.index:exc.append([name,i,'A review panel only; variable feature coverage'])
 save(rows,'dataset_configurations')
 b=sets['B5'].copy()
 for name in ['C5','B6','C6']:
  t=sets[name];assert t.index.isin(b.index).all() and np.allclose(t[F],b.loc[t.index,F])
  for i in b.index.difference(t.index):exc.append([name,i,'explicit input exposure' if name=='C5' else 'outside upstream six-feature '+name+' criteria'])
 save(pd.DataFrame(exc,columns=['panel','id','reason']),'exclusions')
 u=pd.read_csv(P/'field_quality.csv.gz')
 u=u[u.field.isin([A,V,N,C])&u.basis.eq('standalone')]
 x=u.pivot(index=['symbol','fy'],columns='field',values='value').reset_index()
 x[Y]=x.fy.str[-4:].astype(int)
 x=x[x.fy.str[:4].astype(int)+1==x[Y]].set_index(['symbol',Y])
 for off,cols in [(0,[A,V,N,C]),(1,[A,V])]:
  idx=pd.MultiIndex.from_arrays([b.symbol,b[Y]-off])
  for c in cols:b[({A:'prev_assets',V:'prev_sales'}[c] if off else c)]=x[c].reindex(idx).to_numpy()
 assert np.allclose(ratios(b)[F],b[F],atol=1e-10)
 b['later']=b[[c+'_later' for c in F]].any(axis=1)
 assert set(b.index[~b.later])==set(sets['C5'].index)
 b['current_ratio']=sets['B6'].current_ratio
 b['C6']=b.index.isin(sets['C6'].index)
 raw=pd.read_csv(R.parents[1]/'data/raw/Phddata/downloads/fin_core_wide.csv.gz',low_memory=False)
 raw=raw[raw.basis.eq('standalone')&raw.period_type.eq('fiscal')].copy()
 raw.index=raw.symbol+'_'+raw[Y].astype(str)
 b=b.join(raw.loc[~raw.index.duplicated(),['qc_flags','pages','declared_unit_bs','declared_unit_pl','declared_unit_cf','exceptional_items','xyear_notes']])
 b['corrected']=b.index.isin([r.symbol+'_'+str(r.fy_end_year) for r in pd.read_csv(P/'corrections_all.csv').itertuples()])
 save(b,'matrix')
 # Pre-specified purposive strata, adjacent years facilitate independent opening-balance checks.
 sample=[]
 for sym,years in dict(ITC=[2023,2024,2025],DABUR=[2020,2021,2024,2025],MARICO=[2024,2025],JSWSTEEL=[2024,2025],TECHM=[2024,2025],SUVEN=[2024,2025],DMART=[2024,2025],EMAMILTD=[2023,2024],SUBROS=[2023,2024],CERA=[2022,2023],GODREJPROP=[2025],DBREALTY=[2024],INDHOTEL=[2025]).items():
  sample.extend(sym+'_'+str(t) for t in years)
 a=b.loc[sample,K+['industry','status','later','review_scope',A,'pages']].copy()
 assert not a.symbol.isin(pd.read_csv(P/'corrections_all.csv').symbol).any()
 a['asset_quartile']=pd.qcut(b[A],4,labels=False).loc[a.index]+1
 f=R/'verification_selection.csv'
 data=a.to_csv(index=False).encode()
 if f.exists():assert f.read_bytes()==data
 else:f.write_bytes(data)
 print(sha(f),a[['status','later','review_scope','asset_quartile']].apply(pd.Series.value_counts) if False else a.groupby(['status','later','review_scope']).size(),a.asset_quartile.unique())
