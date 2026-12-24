from extra import *
import ast
# Read the prior list as a comparison variable only.
prior=ast.parse((R.parent/'scripts/audit.py').read_text(encoding='utf-8-sig'))
manual=next(ast.literal_eval(z.value) for z in prior.body if isinstance(z,ast.Assign) and getattr(z.targets[0],'id','')=='groups')
meta=pd.read_json(P/'Phddata/data/companies.json').set_index('s')
eq=pd.read_csv(E/'equity.csv');eq.columns=eq.columns.str.strip()
eq=eq.set_index('SYMBOL')
idx=pd.read_csv(E/'total.csv').set_index('Symbol')
assert idx.index.is_unique and eq.index.is_unique
m=meta[['n','k']].join(eq[['NAME OF COMPANY','DATE OF LISTING','ISIN NUMBER']]).join(idx[['Industry','ISIN Code']])
m['manual']=m.index.isin(' '.join(manual.values()).split())
m['old500']=m.index.isin(pd.read_csv(P/'nse.csv').Symbol)
m['micro']=m.index.isin(pd.read_csv(E/'micro.csv').Symbol)
m['reason']=np.select([m['ISIN NUMBER'].isna(),m.Industry.isna(),m['ISIN NUMBER'].ne(m['ISIN Code']),m.Industry.eq('Financial Services'),m.k.ne('core'),m.Industry.eq('Diversified')],['no equity match','no index classification','ISIN conflict','financial services','specialist template','diversified unresolved'],'included')
y=d.fy_end_year
valid=d.period_type.eq('fiscal')&~d.duplicated(K,False)&y.eq(d.fy.str[:4].astype(int)+1)
G=[d.symbol,d.basis]
def previous(x):return x.groupby(G).shift()
pair_ok=valid&previous(valid).eq(True)&y.sub(previous(y)).eq(1)
def lag(x):return previous(x).where(pair_ok)
listing=pd.to_datetime(m['DATE OF LISTING'],format='%d-%b-%Y',errors='coerce')
m['years']=d.groupby('symbol').fy_end_year.nunique()
d['industry']=d.symbol.map(m.Industry)
d['listing_year']=d.symbol.map(listing.dt.year)
d['screen']=np.select([d.symbol.map(m.reason).ne('included'),~valid,d.sector_format.ne('nonfinancial'),y.le(d.listing_year)|d.listing_year.isna(),~y.between(2017,2026)],[d.symbol.map(m.reason).to_numpy(dtype=str),'period','sector format','pre or same listing year','outside window'],'eligible')
base=d.screen.eq('eligible')
for b in ['standalone','consolidated']:m[b]=d[base&d.basis.eq(b)].groupby('symbol').size().reindex(m.index,fill_value=0)
save(m.rename_axis('symbol').reset_index(),'expanded_universe')
save(d.groupby(['basis','screen']).size().rename('rows').reset_index(),'universe_filters')
S=d.basis.eq('standalone')
X=d.copy()
new=pd.DataFrame(False,index=d.index,columns=d.columns)
verified=new.copy();later=new.copy()
for row in v.sort_values('report_end').drop_duplicates(K+['field']).itertuples():
 i=d.index[S&d.symbol.eq(row.symbol)&y.eq(row.fy_end_year)][0]
 if row.result=='match' and row.vintage=='own' and row.symbol not in ['RALLIS','GODREJAGRO','NEWGEN','KRBL','VIPIND']:verified.loc[i,row.field]=True
for row in fix.itertuples():
 i=d.index[S&d.symbol.eq(row.symbol)&y.eq(row.fy_end_year)][0]
 X.loc[i,row.field]=row.reported_crore
 new.loc[i,row.field]=verified.loc[i,row.field]=True
 later.loc[i,row.field]=row.vintage=='comparative'
q=d.qc_flags.fillna('');notes=d.xyear_notes.fillna('')
whole=notes.str.contains('source_report:')|q.str.contains('row_from_next')
fields=[assets,rev,pat,'cfo',tr,inv,'total_equity','total_current_assets','total_current_liabilities','capex','current_borrowings','non_current_borrowings','finance_costs','profit_before_tax']
sec={k:'bs' if k in d.columns[44:70] else 'cf' if k in ['cfo','capex'] else 'pl' for k in fields}
assert sec[assets]=='bs' and sec['total_current_liabilities']=='bs'
actions=notes.str.split(';').explode().loc[lambda x:x.ne('')].str.split(':',expand=True).rename(columns={0:'action',1:'field'})
save(d[K+['fy']].join(actions,how='inner'),'field_actions')
mult={'crore':1,'million':.1,'lakh':.01,'thousand':.0001,'billion':100,'rupees':1e-7}
trusted={};sus={};unit_rows=[]
for k,cols in {'bs':[assets,'total_current_assets',inv,tr],'pl':[rev,'total_income','total_expenses',pat],'cf':['cfo','cfi','cff','capex']}.items():
 f=d['factor_'+k];u=d['declared_unit_'+k];expected=u.map(mult)
 trusted[k]=expected.notna()&f.eq(expected)&~q.str.contains(k+'_unit_(?:corrected|unresolved|rescaled)|unit_inferred')
 r=f/expected
 ratio=(d[cols].abs()/lag(d[cols]).abs().replace(0,np.nan)).replace(0,np.nan)
 scale=np.maximum(ratio,1/ratio)
 extreme_scale=pd.Series(False,index=d.index)
 for z in [10,100,1000,100000,1000000]:
  near=(scale/z-1).abs().le(.2)
  hit=near.sum(axis=1).ge(2)
  extreme_scale|=hit&((z>=1000)|f.ne(lag(f)))
  for i in d.index[hit|np.isclose(np.maximum(r,1/r),z)]:
   unit_rows.append([i,k,z,','.join(near.columns[near.loc[i]]),u[i],f[i],expected[i],r[i]])
 tiny=f.eq(1e-7)&d[cols].abs().max(axis=1).lt(.1)&d[cols].notna().any(axis=1)
 if k=='bs':tiny|=(d.total_assets.lt(1)&d.revenue_from_operations.abs().gt(100)&(f.ne(d.factor_pl)|q.str.contains('implausibly_small')))
 if k=='pl':tiny|=(d.revenue_from_operations.abs().lt(.1)&d.total_assets.gt(100)&f.eq(1e-7))
 if k=='cf':
  tiny|=(d.cfo.abs()>2*d.total_assets.abs())&(f.ne(d.factor_bs)|q.str.contains('unit_inferred|values_replaced'))&d.total_assets.gt(0)
 if k=='cf':tiny|=f.eq(1e-7)&d.cfo.abs().lt(.01)&d.total_assets.gt(500)
 sus[k]=tiny|extreme_scale|previous(extreme_scale).eq(True)&pair_ok|q.str.contains(k+'_unit_unresolved')
 sus[k]|=extreme_scale.groupby(G).shift(-1).eq(True)
 d['unit_'+k]=np.select([sus[k],trusted[k]],['quarantine','consistent'],'uncertain')
urows=pd.DataFrame(unit_rows,columns=['i','statement','scale','moving_fields','declared','applied','expected','ratio']).set_index('i')
save(urows.join(d[K+['pages']]),'scale_patterns')
risk=d[[f'unit_{s}' for s in trusted]].eq('quarantine').any(axis=1)
save(d.loc[risk,K+['pages','declared_unit_bs','declared_unit_pl','declared_unit_cf','factor_bs','factor_pl','factor_cf','unit_bs','unit_pl','unit_cf',assets,rev,'cfo','cfi','cff','capex','qc_flags']],'unit_quarantine')
# Side tests: accounting scope and rounding precision sensitivity.
A=X.total_assets;B=X.total_current_assets;L=X.total_current_liabilities;V=X[rev];N=X[pat];C=X.cfo;T=X[tr];I=X[inv];H=X.total_equity
oldq=pd.read_csv(R.parent/'reports/data_quality_summary.csv').set_index('check')
checks={};amb={};out=[]
def check(name,a,b,section,n,kind):
 diff=a-b
 if kind!='upper':diff=diff.abs()
 f=d['factor_'+section]
 # Interval bounded by integer printed units vs two printed decimals; source does not encode decimals.
 maxerr=.5*n*(f+1e-6)
 minerr=.5*n*(.01*f+1e-6)
 large=diff.gt(maxerr)&f.gt(0)
 uncertain=diff.notna()&(f.isna()|(~large&diff.gt(minerr)))
 checks[name]=large;amb[name]=uncertain
 out.append([name,kind,oldq.at[name,'tested'],oldq.at[name,'alerts'],diff.notna().sum(),large.sum(),uncertain.sum(),diff.isna().sum()])
check('assets_vs_sides',A,X.total_equity_and_liabilities,'bs',2,'identity')
check('assets_vs_parts',A,B+X.total_non_current_assets,'bs',3,'conditional')
check('balance',A,H+L+X.total_non_current_liabilities,'bs',4,'conditional')
check('current_exceeds_assets',B,A,'bs',2,'upper')
check('current_components_exceed',I+T+X.cash_and_equivalents,B,'bs',4,'upper')
check('cf_screen',C+X.cfi+X.cff,X.net_change_in_cash,'cf',4,'conditional')
check('income_screen',V+X.other_income,X.total_income,'pl',3,'conditional')
check('pat_screen',X.profit_before_tax-X.total_tax_expense,N,'pl',3,'conditional')
for k,r0 in oldq.iloc[8:].iterrows():
 if k.startswith('status'):continue
 out.append([k,'behaviour' if k.startswith('jump') else 'diagnostic',r0.tested,r0.alerts,r0.tested,r0.alerts,0,r0.untested])
save(pd.DataFrame(out,columns='screen applicability original_tested original_alerts revised_tested revised_signals precision_uncertain missing'.split()),'quality_comparison')
test=pd.DataFrame(checks)
save(d[K+['fy']].join(test).join(pd.DataFrame(amb).add_suffix('_uncertain')),'identities')
ex={};ok={};high={};fields_out=[]
derived=d.checks.fillna('')
for k in fields:
 st=sec[k]
 ex[k]=whole|notes.str.contains('(?:filled_from_next_prior|replaced_from_next_prior):'+k+'(?:;|$)')|later[k]
 conflict=notes.str.contains('conflict_unresolved:'+k+'(?:;|$)')|q.str.contains('field_label_has_numbers:'+k+'(?:;|$)')
 suspect=sus[st]|conflict
 if k==assets:suspect|=q.str.contains('scale_outlier_assets|total_assets_outlier|negative_total_assets')|test.assets_vs_sides
 if k==rev:suspect|=q.str.contains('scale_outlier_revenue|revenue_outlier|negative_revenue')
 if k in [inv,tr,'total_current_assets']:suspect|=X[k].gt(A)&A.gt(0)
 if k in [inv,tr,assets,rev,'total_current_assets','total_current_liabilities']:suspect|=X[k].lt(0)
 if k=='total_current_assets':suspect|=S&d.symbol.eq('HINDUNILVR')&y.isin([2024,2025])
 if k==tr:suspect|=d.symbol.isin(['ASHOKLEY','COFORGE','DRREDDY','BHARATFORG'])
 if k in [pat,rev]:suspect|=d.symbol.eq('TATACHEM')&y.eq(2020)&S
 if k==assets:suspect|=d.symbol.eq('TRIDENT')&y.eq(2018)&S
 unresolved=suspect&~verified[k]
 ok[k]=X[k].notna()&~unresolved
 extra=notes.str.contains('differs_from_next_report_prior:'+k+'(?:;|$)')
 if st=='bs':extra|=(d.symbol.eq('WIPRO')&S&y.eq(2025))|test.iloc[:,:5].any(axis=1)|pd.DataFrame(amb).iloc[:,:5].any(axis=1)|~(A.notna()&X.total_equity_and_liabilities.notna())|derived.str.contains('derived_total_assets')|q.str.contains('assets_ne_|total_assets_repaired')
 if st=='pl':extra|=test.income_screen|test.pat_screen|derived.str.contains('derived_revenue|derived_pbt')
 if st=='cf':extra|=test.cf_screen|derived.str.contains('derived_cfo')
 high[k]=ok[k]&(verified[k]|(trusted[st]&~extra&~whole&~q.str.contains('implausibly_small')))
 fields_out.append(d[K+['fy']].assign(field=k,raw=d[k],value=X[k],unit=d['unit_'+st],missing=X[k].isna(),future=ex[k],verified=verified[k],corrected=new[k],suspected=unresolved,eligible=ok[k],higher=high[k]))
pd.concat(fields_out).to_csv(R/'field_quality.csv.gz',index=False)
print(m.reason.value_counts())
# Formula evaluation and input lineage
def growth(a):return a/lag(a).where(lag(a)>0)-1
def avg(a):return ((a+lag(a))/2).where((a>0)&lag(a).gt(0))
days=365*T/V.where(V>0)
blank=pd.Series(np.nan,index=d.index)
f={};fh={};fc={};pro=[];denom={};inputs={};fq=[]
def feature(name,now,before,num,den,allow=True):
 ks=[(a,0) for a in now]+[(a,1) for a in before]
 inputs[name]=set(ks)
 def at(x,j):return lag(x.astype(int)).eq(1) if j else x
 raw=(num/den.where(den>0)).where(valid)
 available=valid.copy()
 if before:available&=pair_ok
 row=d.future.copy()
 if before:row|=at(d.future,1)
 later_field=pd.Series(False,index=d.index)
 standard=available.copy();strict=available.copy()
 for k,j in ks:
  later_field|=at(ex[k],j)
  standard&=at(ok[k],j)
  strict&=at(high[k],j)
  row|=at(later[k],j)
 if pat in now:
  scope=S&d.symbol.eq('TATACHEM')&y.eq(2020)
  standard&=~scope;strict&=~scope
 standard&=raw.notna()&allow
 strict&=standard
 if before:
  # Adjacent year alone cannot establish compatible presentation.
  transition=S&((d.symbol.eq('COFORGE')&y.isin([2025,2026]))|(d.symbol.eq('CAPLIPOINT')&y.eq(2018))|(d.symbol.eq('TATACHEM')&y.isin([2020,2021])))
  standard&=previous(base).eq(True)&~transition
  strict&=standard
 f[name]=raw.where(standard)
 fh[name]=raw.where(strict)
 fc[name]=raw.where(strict&~later_field)
 denom[name]=den
 a=base&S
 pro.append([name,' '.join(now),' '.join(before),int(a.sum()),(a&raw.notna()).sum(),(a&standard).sum(),(a&standard&row).sum(),(a&standard&later_field).sum(),(a&standard&~later_field).sum(),(a&strict).sum(),(a&strict&~later_field).sum()])
 fq.append(d.loc[base,K].assign(feature=name,available=raw[base].notna(),row_future=row[base],input_future=later_field[base],retrospective=standard[base],higher=strict[base],explicit_free=(standard&~later_field)[base]))
one=pd.Series(1.,index=d.index)
debt=['current_borrowings','non_current_borrowings','total_equity']
feature('sales_growth',[rev],[rev],V-lag(V),lag(V))
feature('net_margin',[pat,rev],[],N,V)
feature('ROA',[pat,assets],[assets],N,avg(A))
feature('ROE',[pat,'total_equity'],['total_equity'],N,avg(H))
feature('debt_equity',debt,[],blank,H,False)
feature('current_ratio',['total_current_assets','total_current_liabilities'],[],B,L)
feature('interest_cover',['profit_before_tax','finance_costs'],[],blank,X.finance_costs,False)
feature('ocf_margin',['cfo',rev],[],C,V)
feature('cash_conversion',['cfo',pat],[],C,N)
feature('receivables_growth',[tr],[tr],T-lag(T),lag(T))
feature('inventory_growth',[inv],[inv],I-lag(I),lag(I))
feature('accruals',[pat,'cfo',assets],[assets],N-C,avg(A))
feature('asset_growth',[assets],[assets],A-lag(A),lag(A))
feature('receivable_days',[tr,rev],[],365*T,V)
feature('fcf_margin',['cfo','capex',rev],[],C+X.capex.where(X.capex<=0),V)
feature('tr_gap',[tr,rev],[tr,rev],growth(T)-growth(V),one)
feature('stock_gap',[inv,rev],[inv,rev],growth(I)-growth(V),one)
feature('debt_change',debt,debt,blank,H,False)
feature('ocf_assets',['cfo',assets],[],C,A)
feature('days_change',[tr,rev],[tr,rev],days-lag(days),one)
prov=pd.DataFrame(pro,columns='feature current prior base arithmetic retrospective exposed_rows exposed_inputs explicit_free higher higher_free'.split())
save(prov,'feature_provenance')
detail=pd.concat(fq)
detail.to_csv(R/'feature_quality.csv.gz',index=False)
F=pd.DataFrame(f);HIGH=pd.DataFrame(fh);FREE=pd.DataFrame(fc)
sel=['sales_growth','net_margin','asset_growth','ocf_assets','accruals','current_ratio']
sample=base&S
Z=F[sample]
corr=Z.corr();rank=Z.corr(method='spearman')
pairs=[]
for i,k in enumerate(Z):
 for h in list(Z)[i+1:]:
  pairs.append([k,h,(Z[k].notna()&Z[h].notna()).sum(),corr.loc[k,h],rank.loc[k,h],len(inputs[k]&inputs[h])/len(inputs[k]|inputs[h])])
save(pd.DataFrame(pairs,columns='left right overlap pearson spearman input_jaccard'.split()),'feature_redundancy')
dist=Z.describe(percentiles=[.01,.05,.25,.5,.75,.95,.99]).T
dist['missing_pct']=100*Z.isna().mean()
for k,b in denom.items():
 if k in ['tr_gap','stock_gap','days_change']:continue
 dist.loc[k,'nonpositive_base']=(sample&b.le(0)).sum()
 dist.loc[k,'small_positive_base']=(sample&F[k].notna()&b.lt(A.abs()*.001)).sum()
save(dist.rename_axis('feature').reset_index(),'feature_distributions')
for k in sel:
 d[k+'_later']=detail[detail.feature.eq(k)].set_index(K).input_future.reindex(pd.MultiIndex.from_frame(d[K])).to_numpy()
d['verified_fields']=verified[fields].sum(axis=1)
d['corrected_fields']=new[fields].sum(axis=1)
d['accounting_signals']=test.sum(axis=1)
d['missing_core']=X[[rev,pat,assets,'cfo']].isna().sum(axis=1)
d['uncertain_precision']=pd.DataFrame(amb).sum(axis=1)
d['prior_future']=previous(d.future).where(pair_ok)
d['event']=np.select([S&d.symbol.eq('BIOCON')&y.eq(2023),S&d.symbol.eq('TATACHEM')&y.eq(2020)],['stake sale','demerger'],'')
altern=[];peers=[];stats={};outcomes=[]
for label,M in [('A',F),('B',HIGH),('C',FREE)]:
 core=M[sel]
 # Always require comparable sales, PAT, cash and assets. No missing required fields in B/C.
 req=core[['net_margin','ocf_assets']].notna().all(axis=1)
 for basis in ['standalone','consolidated']:
  universe=base&d.basis.eq(basis)
  for n in [2,4,5,6]:
   use=universe&req&core.count(axis=1).ge(n)
   for years in [1,3,5,8]:
    mask=use&use.groupby(d.symbol).transform('sum').ge(years)
    altern.append(dict(dataset=label,basis=basis,min_features=n,min_history=years,firms=d[mask].symbol.nunique(),rows=mask.sum(),**core[mask].count().to_dict()))
 recommended=4 if label=='A' else 6
 reason=np.select([~S,~base,~req,core.count(axis=1).lt(recommended)],['other basis','universe','required margins or assets/CFO','feature count'],'keep')
 outcomes.append(d[K+['fy','screen']].assign(dataset=label,reason=reason))
 mask=reason=='keep'
 a=d.loc[mask,K+['industry','status','unit_bs','unit_pl','unit_cf','accounting_signals','uncertain_precision','missing_core','verified_fields','corrected_fields','future','prior_future','extreme','event','qc_flags','xyear_notes']+[k+'_later' for k in sel]].join(core)
 assert not a.duplicated(K).any()
 if label=='C':assert not a[[k+'_later' for k in sel]].any().any()
 a.to_csv(R/'samples'/('dataset_'+label+'.csv'),index=False)
 sizes=a.groupby(['industry','fy_end_year']).size().rename('n').reset_index()
 sizes['dataset']=label;peers.append(sizes)
 stats[label]=dict(rows=len(a),firms=a.symbol.nunique(),pass_old=a.status.eq('pass').sum(),manual_old=a.status.eq('manual').sum(),unusable_old=a.status.eq('unusable').sum(),prior_manual_list=a.symbol.isin(m.index[m.manual]).sum(),median_peers_ex_self=(sizes.n-1).median(),groups_at_least_10=(sizes.n>=10).sum(),groups=len(sizes),extreme=a.extreme.sum(),any_flag=a.qc_flags.notna().sum(),corrected=(a.corrected_fields>0).sum())
save(pd.concat(outcomes),'exclusion_reasons')
save(pd.DataFrame(altern),'dataset_alternatives')
save(pd.concat(peers),'peer_group_coverage')
save(d[K+['fy','screen','industry','unit_bs','unit_pl','unit_cf','missing_core','future','accounting_signals','uncertain_precision','verified_fields','corrected_fields','extreme','status','event']],'quality_dimensions')
stats['universe']=dict(equity_rows=len(eq),equity_match=m['ISIN NUMBER'].notna().sum(),total_rows=len(idx),industry_match=m.Industry.notna().sum(),micro_match=m.micro.sum(),index500=m.old500.sum(),manual=m.manual.sum(),included=m.reason.eq('included').sum(),new_firms=(~m.manual&m.reason.eq('included')).sum(),standalone=sample.sum(),standalone_firms=d[sample].symbol.nunique(),consolidated=(base&~S).sum())
stats['scale']=dict(quarantine=risk.sum(),firms=d[risk].symbol.nunique(),corrections=len(fix),gland_json=json.loads((P/'Phddata/data/f/GLAND.json').read_text())['b']['standalone']['k']['cfo'])
stats['verification']=pd.crosstab(v.vintage,v.result).T.to_dict()
stats['repair_rows']=d.future.sum()
stats['ledger']=sha((R/'correction_ledger.csv').read_bytes())
stats['ledger_part2']=sha((R/'correction_ledger_part2.csv').read_bytes())
(R/'summary.json').write_text(json.dumps(stats,default=lambda x:x.item(),indent=2))
save(pd.DataFrame([[p.name,p.stat().st_size,sha(p.read_bytes()),U.get(p.stem,'https://archives.nseindia.com/content/'+dict(total='indices/ind_niftytotalmarket_list.csv',micro='indices/ind_niftymicrocap250_list.csv',equity='equities/EQUITY_L.csv').get(p.stem,'')) if p.suffix in ['.pdf','.csv'] and 'transcription' not in p.name else 'see source_verification.csv'] for p in E.iterdir() if p.is_file()],columns=['artifact','bytes','sha256','source']),'evidence_manifest')

stats['verification_firms']=v.symbol.nunique()
stats['verification_years']=v.groupby(K).ngroups
stats['verification_status']=pd.crosstab(v.old_status,v.result).T.to_dict()
stats['file_count']=len(list(E.glob('*.pdf')))
stats['manual_standalone']=int((sample&d.symbol.isin(m.index[m.manual])).sum())
stats['repair_fields']=actions.action.value_counts().to_dict()
stats['listing_conflicts']=int((m['ISIN NUMBER'].notna()&m['ISIN Code'].notna()&m['ISIN NUMBER'].ne(m['ISIN Code'])).sum())
stats['prior_exposure_B']=0
results=[]
for label in 'ABC':
 a=pd.read_csv(R/'samples'/('dataset_'+label+'.csv'))
 assert not a.duplicated(K).any()
 assert (a.basis=='standalone').all()
 keys=pd.MultiIndex.from_frame(a[K])
 if label!='A':assert a[sel].notna().all().all()
 mask=pd.MultiIndex.from_frame(d[K]).isin(keys)
 stats[label]['either_row_flag']=(mask&(d.future|previous(d.future).eq(True))).sum()
 stats[label]['any_selected_future']=a[[k+'_later' for k in sel]].where(a[sel].notna().set_axis([k+'_later' for k in sel],axis=1),False).any(axis=1).sum()
 stats[label]['prior_list_firms']=a[a.symbol.isin(m.index[m.manual])].symbol.nunique()
 stats[label]['nse500_firms']=a[a.symbol.isin(m.index[m.old500])].symbol.nunique()
 stats[label]['year_counts']=a.groupby('fy_end_year').size().to_dict()
 stats[label]['entirely_new']=a[~a.symbol.isin(m.index[m.old500])].shape[0]
 stats[label]['prior_both_pass']=(mask&d.status.eq('pass')&previous(d.status).eq('pass')).sum()
 stats[label]['feature_counts']=a[sel].count().to_dict()
 for symbol,basis,year in keys:
  g=v[(v.symbol==symbol)&v.fy_end_year.eq(year)]
  if len(g)==0:continue
  h=v[(v.symbol==symbol)&v.fy_end_year.eq(year-1)]
  for k in sel:
   need=inputs[k]
   def evidence_count(own):
    cnt=0
    for field,j in need:
     source=h if j else g
     source=source[(source.field==field)&(source.vintage.eq('own') if own else source.field.notna())]
     if (source.reported_crore-X.loc[S&d.symbol.eq(symbol)&y.eq(year-j),field].iloc[0]).abs().lt(1e-6).any():cnt+=1
    return cnt
   results.append([label,symbol,year,k,len(need),evidence_count(True),evidence_count(False)])
result=pd.DataFrame(results,columns='dataset symbol year feature inputs original_matches any_matches'.split())
save(result,'verification_overlap')
stats.pop('prior_exposure_B')
stats['B_all_inputs_original']=int(result[result.dataset.eq('B')].groupby(['symbol','year']).apply(lambda g:g.inputs.eq(g.original_matches).all()).sum())
stats['B_repaired']=stats['B']['rows']-stats['C']['rows']
save(v.groupby(['edition','vintage','result']).size().rename('n').reset_index(),'edition_checks')
save(pd.concat([Z.quantile([.01,.5,.99]).T.add_suffix('_broad'),HIGH.loc[sample,sel].dropna().quantile([.01,.5,.99]).T.add_suffix('_strict')],axis=1).rename_axis('feature').reset_index(),'sensitivity')
save(d[base&d.symbol.isin(m.index[m.reason.eq('included')])][K+['industry','status']].join(F).join(HIGH.add_prefix('high_')),'feature_values')
for name,x in [('broad',F[sample]),('complete',HIGH.loc[sample,sel].dropna())]:
 for method in ['pearson','spearman']:
  save(x.corr(method=method).rename_axis('feature').reset_index(),name+'_'+method)
for name,x in [('A',F),('B',HIGH),('C',FREE)]:
 keys=pd.read_csv(R/'samples'/('dataset_'+name+'.csv'))[K]
 a=d[K].merge(keys,on=K,how='left',indicator=True)
 mask=a._merge.eq('both')
 assert not (mask&~sample).any()
 assert not (mask&X[assets].le(0)).any()
 if name!='A':assert x.loc[mask,sel].notna().all(axis=1).all()
assert len(prov)==20 and len(pairs)==190
assert set(FREE[sel].dropna().index)<=set(HIGH[sel].dropna().index)
assert stats['C']['any_selected_future']==0
(R/'summary.json').write_text(json.dumps(stats,default=lambda x:x.item(),indent=2))
print('checks passed')
