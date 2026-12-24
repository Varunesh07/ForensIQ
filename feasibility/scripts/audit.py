from pathlib import Path
import pandas as pd,numpy as np,json,hashlib,subprocess,os
R=Path('feasibility/reports')
S=R.parent/'samples'
P=Path('data/raw/Phddata')
def save(df,name,path=R):df.to_csv(path/(name+'.csv'),index=False)
def load(n):return pd.read_csv(P/'downloads'/('fin_'+n+'.csv.gz'),low_memory=False)
d=load('core_wide')
t=load('tidy')
meta=pd.read_json(P/'data/companies.json').set_index('s')
key=['symbol','basis','fy']
short=key[:2]+['fy_end_year']
stats={}
def stat(name,value):stats[name]=int(value)
commit=subprocess.check_output(['git','-C',str(P),'rev-parse','HEAD'],text=True).strip()
files=[]
for p in P.parent.rglob('*'):
 if not p.is_file() or '.git' in p.parts:continue
 url='https://raw.githubusercontent.com/PhdSatyam/Phddata/'+commit+'/'+p.relative_to(P).as_posix() if P in p.parents else {'nse.csv':'https://archives.nseindia.com/content/indices/ind_nifty500list.csv','500.csv':'https://www.niftyindices.com/IndexConstituent/ind_nifty500list.csv','nifty.csv':'https://www.niftyindices.com/IndexConstituent/ind_niftytotalmarket_list.csv'}.get(p.name,'see verification log')
 files.append([p.as_posix(),p.stat().st_size,url,hashlib.sha256(p.read_bytes()).hexdigest()])
save(pd.DataFrame(files,columns=['path','bytes','url','sha256']),'manifest')
fields=list(d.columns[15:-1])
for name,x in [('core',d),('tidy',t)]+[(n,load(n+'_wide')) for n in ['bank','nbfc','insurer']]:
 stat(name+'_rows',len(x));stat(name+'_symbols',x.symbol.nunique())
 stat(name+'_duplicates',x.duplicated(short+['field'] if name=='tidy' else key).sum())
 stat(name+'_exact_duplicates',x.duplicated().sum())
 if name!='tidy':
  stat(name+'_future',x.xyear_notes.str.contains('filled_from|replaced_from|source_report',na=False).sum())
  save(x.qc_flags.str.split(';').explode().value_counts().reset_index(),'flags_'+name)
stat('tidy_fields',t.field.nunique());stat('core_columns_financial_including_raw',len(fields))
stat('tidy_scale_flags',t.flagged_scale_outlier.sum())
stat('metadata_rows',len(meta));stat('duplicate_names',meta.n.duplicated().sum());stat('duplicate_symbols',meta.index.duplicated().sum())
stat('missing_metadata',len(set(d.symbol)-set(meta.index)))
stat('end_collisions',d.duplicated(short).sum())
stat('company_periods',len(d.drop_duplicates(['symbol','fy'])))
stat('company_years',len(d.drop_duplicates(['symbol','fy_end_year'])))
stat('both_bases',d.groupby(['symbol','fy']).basis.nunique().eq(2).sum())
d=d.sort_values(short).reset_index(drop=True)
save(d.sample(30,random_state=18),'raw_sample',S)
y=d.fy_end_year
stat('first',y.min());stat('last',y.max())
valid=d.period_type.eq('fiscal')&~d.duplicated(short,False)&y.eq(d.fy.str[:4].astype(int)+1)
def runs(x):
 return x.groupby(key[:2]).fy_end_year.apply(lambda a:a.groupby(a.diff().ne(1).cumsum()).size().max()).groupby(level=0).max()
co=d.groupby('symbol').agg(rows=('fy','size'),years=('fy_end_year','nunique'),first=('fy_end_year','min'),last=('fy_end_year','max'))
co['run']=runs(d[valid])
for i in [3,5,8,10]:stat('run_'+str(i),co.run.ge(i).sum())
core='total_assets revenue_from_operations profit_for_year cfo'.split()
for label,cols in [('three_anchors',core),('expanded',core+' total_equity total_current_assets total_current_liabilities profit_before_tax cfi cff'.split()),('all_columns',fields[:66])]:
 m=d[cols].notna().all(axis=1)
 stat(label,m.sum());stat(label+'_firms',d.symbol[m].nunique())
 co[label]=m.groupby(d.symbol).sum()
save(co.reset_index(),'company_year_coverage')
year=d.groupby('fy_end_year').agg(rows=('symbol','size'),companies=('symbol','nunique')).join(pd.crosstab(y,d.basis))
save(year.reset_index(),'year_counts')
notes=d.xyear_notes.str.split(';').explode().dropna().str.split(':',expand=True)
save(notes.groupby([0,1]).size().rename('mentions').reset_index().rename(columns={0:'action',1:'field_or_period'}),'repair_fields')
future=d.xyear_notes.str.contains('filled_from|replaced_from|source_report',na=False)
stat('future_company_years',len(d[future].drop_duplicates(['symbol','fy_end_year'])))
stat('remaining_rows',(~future).sum())
for c in ['period_type','basis','sector_format','checks']:
 for a,b in d[c].str.split().explode().value_counts().items():stat(c+'_'+a,b)
print(stats,flush=True)
print(notes.head(),notes[0].unique(),flush=True)

q=d.qc_flags.fillna('')
checks=d.checks.fillna('')
bad=q.str.contains('outlier|unresolved|negative_|implausible|exceed|ne_equity|row_from')|checks.str.contains('MISMATCH')
A=d.total_assets; B=d.total_current_assets; L=d.total_current_liabilities; E=d.total_equity
V=d.revenue_from_operations; N=d.profit_for_year; C=d.cfo; I=d.inventories; T=d.trade_receivables
F=d.finance_costs; H=d.profit_before_tax; D=d.current_borrowings+d.non_current_borrowings
liab=L+d.total_non_current_liabilities
tests={}
def test(label,x,z,upper=False):
 diff=x-z
 tests[label]=(diff if upper else diff.abs()).gt(.02+.001*np.maximum(x.abs(),z.abs())).where(diff.notna()).astype('boolean')
test('assets_vs_sides',A,d.total_equity_and_liabilities)
test('assets_vs_parts',A,B+d.total_non_current_assets)
test('balance',A,E+liab)
test('current_exceeds_assets',B,A,True)
test('current_components_exceed',I+T+d.cash_and_equivalents,B,True)
test('cf_screen',C+d.cfi+d.cff,d.net_change_in_cash)
test('income_screen',V+d.other_income,d.total_income)
test('pat_screen',H-d.total_tax_expense,N)
for k,f in dict(bs=1,pl=1,cf=1).items():
 z=d['declared_unit_'+k].map(dict(crore=1,lakh=.01,million=.1,billion=100,rupees=1e-7,thousand=.0001))
 test('factor_'+k,d['factor_'+k]*1e8,z*1e8)
def lag(x):
 g=[d.symbol,d.basis]
 return x.groupby(g).shift().where(valid&valid.groupby(g).shift(fill_value=False)&y.groupby(g).diff().eq(1))
def ratio(x,z):return x/z.where(z>0)
def growth(x):return ratio(x,lag(x))-1
def avg(x):return ((x+lag(x))/2).where((x>0)&(lag(x)>0))
extreme=pd.Series(False,index=d.index)
for k in 'total_assets revenue_from_operations inventories trade_receivables'.split():
 r=growth(d[k])+1
 tests['jump_'+k]=((r>5)|(r<.2)).where(r.notna()).astype('boolean')
 extreme|=tests['jump_'+k].fillna(False)
for k in 'total_assets total_current_assets total_current_liabilities inventories trade_receivables trade_payables property_plant_equipment current_borrowings non_current_borrowings cash_and_equivalents'.split():
 tests['negative_'+k]=(d[k]<0).where(d[k].notna()).astype('boolean')
tests=pd.DataFrame(tests)
warnings=tests.fillna(False).any(axis=1)
unusable=~valid|A.le(0)|d[core].isna().any(axis=1)|q.str.contains('unit_unresolved')
d['status']=np.select([unusable,q.ne('')|warnings|checks.str.contains('incomplete|MISMATCH|no_')],['unusable','manual'],'pass')
d['future']=future
d['extreme']=extreme
d['issues']=tests.fillna(False).apply(lambda r:' '.join(r.index[r]),axis=1)
for a,b in d.status.value_counts().items():stat(a,b)
save(pd.DataFrame({'tested':tests.count(),'alerts':tests.sum(),'untested':tests.isna().sum()}).rename_axis('check').reset_index(),'data_quality_summary')
save(d.loc[d.status.ne('pass'),key+core+['status','qc_flags','checks','issues','xyear_notes']],'suspicious_records',S)
save(d[key+['status','future','extreme','issues']],'triage')
matrix=[]
def field(label,k,statement,problem='',mode='direct',x=None):
 if x is None:x=d[k] if k else pd.Series(np.nan,index=d.index)
 m=x.notna()
 matrix.append([label,k,statement,mode,m.sum(),round(100*(~m).mean(),2),x.eq(0).sum(),x.lt(0).sum(),','.join(map(str,sorted(y[m].unique()))),d.symbol[m].nunique(),problem or 'Check unit, label alignment and next-report notes'])
for k in fields:
 field(k,k,'PL' if fields.index(k)<29 else 'CF' if k in fields[55:66] else 'BS',dict(revenue_from_operations='Sometimes derived, inspect checks',total_income='Includes other income, not necessarily sales',profit_for_year='Group PAT may include NCI',trade_payables='MSME split may be partial',capex='Sign and purchase scope uncertain',depreciation_amortisation='Combined only',total_assets='May be derived from opposite side',finance_costs='Includes non-interest costs',cash_and_equivalents='Exclude other bank balances').get(k,''))
field('total liabilities','total_current_liabilities + total_non_current_liabilities','BS','Requires exhaustive classification','derived',liab)
field('borrowings subtotal','current_borrowings + non_current_borrowings','BS','May omit leases and maturities','derived',D)
for k,why in [('total revenue','total_income is broader'),('EBIT','Finance costs are not pure interest'),('interest expense','finance_costs is broader'),('total interest-bearing debt','Incomplete lease and maturity detail'),('depreciation','Combined with amortisation'),('COGS','Expense by nature lacks production allocation')]:
 field(k,'','BS' if 'debt' in k else 'PL',why,'unavailable')
save(pd.DataFrame(matrix,columns='field source statement mode non_null missing_pct zero negative years companies caveat'.split()),'financial_field_availability')
print(list(enumerate(fields)),flush=True)
fs={};rows=[]
def feat(name,formula,cols,x,prior,edge,peer='within narrow peers'):
 if x is None:x=pd.Series(np.nan,index=d.index)
 x=x.where(valid)
 fs[name]=x
 rows.append([name,formula,cols,prior,x.count(),round(100*x.notna().mean(),2),edge,peer])
v,tg,ig=growth(V),growth(T),growth(I)
days=ratio(T*365,V)
rev='revenue_from_operations'
pat='profit_for_year'
rec='trade_receivables'
assets='total_assets'
debt='current_borrowings non_current_borrowings total_equity'
feat('sales_growth','g(sales)',rev,v,1,'small base and mergers')
feat('net_margin','PAT/sales',pat+' '+rev,ratio(N,V),0,'loss retained')
feat('ROA','PAT/avg(assets)',pat+' '+assets,ratio(N,avg(A)),1,'asset light businesses')
feat('ROE','PAT/avg(equity)',pat+' total_equity',ratio(N,avg(E)),1,'both balances positive, includes NCI')
feat('debt_equity','interest debt/equity',debt+' missing full debt',None,0,'lease scope','defer')
feat('current_ratio','CA/CL','total_current_assets total_current_liabilities',ratio(B,L),0,'working capital cycle')
feat('interest_cover','EBIT/interest','missing EBIT and interest',None,0,'finance costs broader','defer')
feat('ocf_margin','CFO/sales','cfo '+rev,ratio(C,V),0,'cash classification')
feat('cash_conversion','CFO/PAT','cfo '+pat,ratio(C,N),0,'positive PAT only, unstable near zero','conditional')
feat('receivables_growth','g(TR)',rec,tg,1,'factoring')
feat('inventory_growth','g(stock)','inventories',ig,1,'seasonality','goods only')
feat('accruals','(PAT-CFO)/avg(assets)',pat+' cfo '+assets,ratio(N-C,avg(A)),1,'cash classification')
feat('asset_growth','g(assets)',assets,growth(A),1,'acquisitions')
feat('receivable_days','365*TR/sales',rec+' '+rev,days,0,'closing TR and all sales proxy','conditional')
feat('fcf_margin','(CFO-capital spend)/sales','cfo capex '+rev,ratio(C+d.capex.where(d.capex<=0),V),0,'negative outflow assumption','sensitivity only')
feat('tr_gap','g(TR)-g(sales)',rec+' '+rev,tg-v,1,'credit mix')
feat('stock_gap','g(stock)-g(sales)','inventories '+rev,ig-v,1,'seasonality','goods only')
feat('debt_change','delta(debt/equity)',debt+' missing full debt',None,1,'nonpositive equity excluded','defer')
feat('ocf_assets','CFO/assets','cfo '+assets,ratio(C,A),0,'closing assets')
feat('days_change','delta(days)',rec+' '+rev,days-lag(days),1,'proxy drift','conditional')
features=pd.DataFrame(fs)
save(pd.DataFrame(rows,columns='feature formula required prior rows pct edge comparison'.split()),'financial_feature_feasibility')
nse=pd.read_csv('data/raw/nse.csv').set_index('Symbol')
stat('nse_rows',len(nse));stat('nse_matches',len(nse.index.intersection(meta.index)))
stat('nse_isin_duplicates',nse['ISIN Code'].duplicated().sum())
groups={
'IT services':'BSOFT COFORGE CYIENT HCLTECH HEXT INFY KPITTECH LTTS LTM MPHASIS PERSISTENT TCS TATAELXSI TATATECH TECHM WIPRO ZENSARTECH',
'Vehicles':'BAJAJ-AUTO EICHERMOT FORCEMOT HEROMOTOCO HYUNDAI M&M MARUTI TVSMOTOR ASHOKLEY ESCORTS',
'Components':'ARE&M APOLLOTYRE BALKRISIND BHARATFORG BOSCHLTD CEATLTD CRAFTSMAN ENDURANCE EXIDEIND GABRIEL JBMA JKTYRE MRF MINDACORP MSUMI RKFORGE SHRIPISTON MOTHERSON SANSERA SCHAEFFLER SONACOMS UNOMINDA ZFCVINDIA',
'Pharma':'ABBOTINDIA ACUTAAS AJANTPHARM ALKEM AUROPHARMA BIOCON CAPLIPOINT CIPLA DIVISLAB DRREDDY EMCURE GLAND GLAXO GLENMARK GRANULES IPCALAB LAURUSLABS LUPIN MANKIND NATCOPHARM NEULANDLAB PPLPHARMA SUNPHARMA TORNTPHARM WOCKPHARMA ZYDUSLIFE',
'FMCG':'BRITANNIA CCL COLPAL DABUR EMAMILTD GILLETTE GODREJCP HINDUNILVR HONASA ITC LTFOODS MARICO NESTLEIND PATANJALI TATACONSUM ZYDUSWELL',
'Cement':'ACC AMBUJACEM DALBHARAT INDIACEM JKCEMENT JSWCEMENT NUVOCO SHREECEM RAMCOCEM ULTRACEMCO',
'Textiles':'KPRMILL PAGEIND TRIDENT VTL WELSPUNLIV',
'Chemicals':'AARTIIND AETHER ANURAS ATUL CLEAN DEEPAKNTR FLUOROCHEM HSCL JUBLINGREA NAVINFLUOR PCBL PIIND PIDILITIND SRF SUMICHEM TATACHEM UPL'}
mapping={s:k for k,v in groups.items() for s in v.split()}
cross=nse.join(meta[['n','k']],how='left')
cross['hypothesis']=cross.index.map(mapping)
save(cross.reset_index(),'symbol_review',Path('data/interim'))
d['industry']=d.symbol.map(mapping)
d['name']=d.symbol.map(meta.n)
d['n_features']=features.drop(columns='fcf_margin').count(axis=1)
mask=pd.Series(True,index=d.index)
steps=[]
def step(label,m):
 global mask
 mask=mask&m
 a=d[mask]
 steps.append([label,len(a),a.symbol.nunique(),len(a.drop_duplicates(['symbol','fy_end_year']))])
step('core',mask)
step('NSE symbol match',d.symbol.isin(nse.index))
step('nonfinancial allowlist',d.industry.notna()&d.symbol.map(nse.Industry).ne('Financial Services')&d.symbol.map(meta.k).eq('core')&d.sector_format.eq('nonfinancial'))
step('standalone',d.basis.eq('standalone'))
step('FY2017-26',y.between(2017,2026))
base=d[mask]
step('eligible anchors and period',~unusable)
step('no severe source warning',~bad)
step('positive sales and nonnegative stocks',V.gt(0)&~tests.filter(regex='negative').fillna(False).any(axis=1))
step('balance checks',~tests.iloc[:,:5].fillna(False).any(axis=1))
# Hand-checked standalone cells, see verify.py. Exclude affected years before computing lag eligibility.
confirmed=(d.symbol.eq('GLAND')&y.isin([2025,2026]))|(d.symbol.eq('TRIDENT')&y.eq(2018))|(d.symbol.eq('WIPRO')&y.eq(2025))
step('quarantine confirmed mismatches',~confirmed)
eligible=mask.copy()
for row in rows:
 if row[3]:features.loc[~lag(eligible.astype(int)).eq(1),row[0]]=np.nan
d['n_features']=features.drop(columns='fcf_margin').count(axis=1)
step('at least ten excluding FCF',d.n_features.ge(10))
pool=d[mask]
def counts(a):return a.groupby('industry').agg(firms=('symbol','nunique'),years=('symbol','size'))
industry=counts(base).join(counts(pool).add_prefix('eligible_')).join(counts(pool[pool.status.eq('pass')]).add_prefix('pass_'))
step('at least five eligible years',d.symbol.isin(pool.symbol.value_counts().loc[lambda x:x>=5].index))
candidate=d.loc[mask,key+['name','industry','status','future','extreme','issues','qc_flags','checks','xyear_notes','n_features']+core].join(features.drop(columns='fcf_margin'))
save(candidate,'candidate_mvp_sample',S)
save(pd.DataFrame(steps,columns=['stage','rows','firms','company_years']),'filters')
industry=industry.join(counts(candidate).add_prefix('candidate_')).fillna(0).astype(int)
save(industry.reset_index(),'industry_coverage')
for label,m in [('candidate',mask),('pool',pool.index.to_series().reindex(d.index).notna()),('candidate_pass',mask&d.status.eq('pass')),('candidate_future',mask&future),('candidate_clean_pair',mask&~future&lag((~future).astype(int)).eq(1))]:
 stat(label,m.sum());stat(label+'_firms',d[m].symbol.nunique())
stat('candidate_run8',runs(d[mask]).ge(8).sum())
save(pd.DataFrame(stats.items(),columns=['metric','value']),'dataset_inventory')
(R/'summary.json').write_text(json.dumps(dict(commit=commit,**stats),indent=2))
print(steps,industry,flush=True)
os.environ['MPLCONFIGDIR']=str(Path('data/interim').resolve())
import matplotlib.pyplot as plt
for label,data in [('coverage',year[['companies','standalone','consolidated']]),('industry',industry[['years','eligible_years','candidate_years']]),('missing',d[core+['total_equity','inventories',rec,'capex','current_borrowings','finance_costs']].isna().mean().mul(100))]:
 ax=data.plot.bar(figsize=(10,5),color=['#117777','#d49332','#254565'] if label!='missing' else '#117777',rot=35)
 ax.set_ylabel({'coverage':'Count','industry':'Standalone years','missing':'Missing (%)'}[label])
 plt.tight_layout();plt.savefig(R.parent/'figures'/(label+'.png'));plt.close()
candidate[['sales_growth','net_margin','accruals','ocf_assets']].hist(bins=45,log=True,figsize=(10,6),color='#117777')
plt.tight_layout();plt.savefig(R.parent/'figures/distributions.png')
fixed='sales_growth net_margin ROA ocf_margin accruals asset_growth ocf_assets receivables_growth receivable_days tr_gap'.split()
candidate['prior_future']=lag(future.astype(int)).loc[candidate.index]
candidate['prior_status']=lag(d.status).loc[candidate.index]
candidate['fixed10']=candidate[fixed].notna().all(axis=1)
candidate['both_pass']=candidate.status.eq('pass')&candidate.prior_status.eq('pass')
candidate=candidate.drop(columns=['debt_equity','debt_change','interest_cover'])
save(candidate,'candidate_mvp_sample',S)
save(features[mask].count().rename('available').rename_axis('feature').reset_index(),'candidate_features')
save(candidate.groupby(['industry','fy']).agg(n=('symbol','size'),fixed=('fixed10','sum'),both_pass=('both_pass','sum')).reset_index(),'peer_sizes')
save(d.loc[mask,key+['pages','declared_unit_bs','declared_unit_cf','declared_unit_pl']+fields[:68]],'candidate_inputs',Path('data/interim'))
save(d[mask|eligible].loc[eligible,key+core+['industry','status','future','issues','n_features']].join(features),'eligible_pool',Path('data/interim'))
for k in ['fixed10','both_pass']:
 stat(k,candidate[k].sum())
stat('strict10',(candidate.fixed10&candidate.both_pass).sum())
stat('flagged_tidy_period_basis',len(t[t.flagged_scale_outlier.eq(1)].drop_duplicates(short)))
stat('flagged_tidy_company_year',len(t[t.flagged_scale_outlier.eq(1)].drop_duplicates(['symbol','fy_end_year'])))
stat('all_notes',d.xyear_notes.notna().sum())
stat('core_flagged',q.ne('').sum())
stat('negative_equity',E.lt(0).sum())
stat('loss',N.lt(0).sum())
stat('both_future_free_years',d.groupby(['symbol','fy_end_year']).future.any().eq(False).sum())
stat('joint_anchor_disagreement',(d[valid].groupby(['symbol','fy_end_year'])[core].nunique().gt(1).any(axis=1)).sum())
stat('same_anchors_both',d[valid].dropna(subset=core).duplicated(['symbol','fy_end_year']+core).sum())
save(meta[meta.n.duplicated(False)].reset_index()[['s','n','k']],'repeated_names')
save(d.loc[d.duplicated(short,False),key+['period_type','fy_end_year']],'period_collisions')
save(d.groupby(['declared_unit_bs','factor_bs'],dropna=False).size().rename('rows').reset_index(),'unit_combinations')
save(t.groupby('field').agg(rows=('symbol','size'),symbols=('symbol','nunique'),scale_flagged=('flagged_scale_outlier','sum')).reset_index(),'tidy_dictionary')
for n in ['bank','nbfc','insurer']:
 x=load(n+'_wide')
 notes2=x.xyear_notes.str.split(';').explode().dropna().str.split(':',expand=True)
 save(notes2.groupby([0,1]).size().rename('mentions').reset_index().rename(columns={0:'action',1:'field_or_period'}),'repair_'+n)
stat('fy_suffix_conflict',d.fy.str[-4:].astype(int).ne(y).sum())
stat('nse_financial_misclassified',d.loc[d.symbol.map(nse.Industry).eq('Financial Services')&d.sector_format.eq('nonfinancial'),'symbol'].nunique())
stat('nse_duplicate_symbols',nse.index.duplicated().sum())
for k in core:
 x=d[valid][short+[k]].merge(t[t.field.eq(k)],on=short,validate='1:1').dropna(subset=[k])
 stat('tidy_overlap_'+k,len(x))
 stat('tidy_difference_'+k,(abs(x[k]-x.value_crore_or_as_printed)>1e-6).sum())
save(pd.DataFrame(stats.items(),columns=['metric','value']),'dataset_inventory')
(R/'summary.json').write_text(json.dumps(dict(commit=commit,**stats),indent=2))

