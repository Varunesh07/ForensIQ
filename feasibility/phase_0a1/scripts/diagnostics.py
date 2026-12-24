"""Run after recover.py. Selection sensitivity uses only emitted audit artifacts."""
import pandas as pd, numpy as np, hashlib,json,re,csv,gzip
from pathlib import Path
R=Path(__file__).resolve().parents[1];P=R.parents[1]/'data/raw';E=R/'evidence'
def df(name):return pd.read_csv(R/(name+'.csv'),low_memory=False)
def save(x,name):x.to_csv(R/(name+'.csv'),index=False)
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
summary=json.loads((R/'summary.json').read_text())
m=df('expanded_universe').set_index('symbol')
z=df('feature_values')
s5=['sales_growth','net_margin','asset_growth','ocf_assets','accruals']
s6=s5+['current_ratio']
key=['symbol','basis','fy_end_year']
quality=pd.read_csv(R/'feature_quality.csv.gz')
quality=quality[quality.feature.isin(s6)]
flags=quality.pivot(index=key,columns='feature',values='input_future')
z=z.set_index(key)
checks=[]
for kind,subset in [('five',s5),('six',s6)]:
 a=z[['high_'+k for k in subset]].set_axis(subset,axis=1).dropna()
 a=a.join(z[['industry','status']]).join(flags[subset].add_suffix('_later'))
 for basis in ['standalone','consolidated']:
  for exposure in [True,False]:
   b=a[a.index.get_level_values('basis')==basis].reset_index()
   if not exposure:b=b[~b[[k+'_later' for k in subset]].any(axis=1)]
   if kind=='five' and basis=='standalone':save(b,'samples/fixed_five_'+('B' if exposure else 'C'))
   for history in [1,3,5,8]:
    h=b[b.groupby('symbol').symbol.transform('size')>=history]
    peer=h.groupby(['industry','fy_end_year']).size()
    checks.append([kind,basis,'B' if exposure else 'C',history,len(h),h.symbol.nunique(),peer.median(),(peer>=10).sum(),h.fy_end_year.min(),h.fy_end_year.max()])
sensitivity=pd.DataFrame(checks,columns='panel basis quality min_history rows firms median_cell groups_ge10 first last'.split())
save(sensitivity,'fixed_panel_comparison')
summary['fixed_five']=sensitivity.query("panel=='five' and basis=='standalone' and min_history==1").set_index('quality')[['rows','firms']].to_dict('index')
# BRSR metadata counts: word-level NIC only, not inferred sectors.
nic=set();qc={};nc=0
with gzip.open(P/'Phddata/downloads/brsr_section_A.csv.gz','rt',encoding='utf-8-sig') as h:
 for r in csv.DictReader(h):
  nc+=1
  if re.search(r'\bNIC\b',' '.join(r['c'+str(j)] for j in range(1,16)),re.I):nic.add(r['symbol'])
  qc[r['qc']]=qc.get(r['qc'],0)+1
save(pd.DataFrame(qc.items(),columns=['flag','rows']),'brsr_qc')
summary['brsr']=dict(rows=nc,NIC_token_symbols=len(nic),unclassified_with_NIC=len(nic&set(m.index[m.Industry.isna()])))
# Verify membership against the second exchange file and record all match failures.
micro=pd.read_csv(E/'micro.csv').set_index('Symbol')
idx=pd.read_csv(E/'total.csv').set_index('Symbol')
summary['micro_rows']=len(micro)
summary['micro_absent_total']=len(micro.index.difference(idx.index))
summary['micro_sector_conflicts']=int(micro.Industry.ne(idx.Industry.reindex(micro.index)).sum())
summary['universe_reasons']=m.reason.value_counts().to_dict()
summary['class_counts']={}
peers=[];sample_keys={}
for label in ['A','B','C','fixed_five_B','fixed_five_C']:
 t=df('samples/'+('dataset_' if len(label)==1 else '')+label)
 sample_keys[label]=set(t.set_index(key).index)
 for sector,g in t.groupby('industry'):
  sizes=g.groupby('fy_end_year').size()
  peers.append([label,sector,g.symbol.nunique(),len(g),sizes.min(),sizes.median(),sizes.max(),(sizes>=10).sum()])
 summary['class_counts'][label]=dict(industry=t.industry.nunique(),years=t.fy_end_year.nunique(),micro_only=int(t.symbol.isin(m.index[m.micro&~m.old500]).sum()),duplicate_key=int(t.duplicated(key).sum()))
save(pd.DataFrame(peers,columns='dataset industry companies observations smallest_nonempty median_nonempty largest years_ge10'.split()),'industry_comparison')
assert sample_keys['C']<=sample_keys['B']<=sample_keys['A']
assert sample_keys['C']<=sample_keys['fixed_five_C']<=sample_keys['fixed_five_B']
assert sample_keys['B']<=sample_keys['fixed_five_B']
# Denominators and scale. Each field receives an individual exclusion or provenance marker.
fx=pd.read_csv(R/'field_quality.csv.gz')
fx=fx[fx.basis.eq('standalone')].merge(z.reset_index()[key],on=key)
summary['selected_quarantine']=int(fx[fx.field.isin(['total_assets','cfo','revenue_from_operations','profit_for_year','total_current_assets','total_current_liabilities'])].suspected.sum())
save(fx.groupby('field').agg(rows=('symbol','size'),missing=('missing','sum'),suspect=('suspected','sum'),higher=('higher','sum'),retrospective=('eligible','sum'),future=('future','sum'),overrides=('corrected','sum')).reset_index(),'field_summary')
values=fx.pivot(index=['symbol','fy_end_year'],columns='field',values='value').reset_index()
for col in ['trade_receivables','inventories','revenue_from_operations','total_assets']:
 values['previous_'+col]=values.groupby('symbol')[col].shift().where(values.groupby('symbol').fy_end_year.diff().eq(1))
a=df('samples/dataset_A')
b=df('samples/dataset_B')
# Near-zero denominators using 0.1% of same-year assets as a review trigger.
diag=[]
for label,frame in [('all',z.reset_index().query("basis=='standalone'")),('A',a),('B',b)]:
 h=frame.merge(values,on=['symbol','fy_end_year'])
 for name,den in [('tr_gap',['previous_trade_receivables','previous_revenue_from_operations']),('stock_gap',['previous_inventories','previous_revenue_from_operations']),('days_change',['revenue_from_operations','previous_revenue_from_operations']),('net_margin',['revenue_from_operations']),('current_ratio',['total_current_liabilities']),('sales_growth',['previous_revenue_from_operations']),('asset_growth',['previous_total_assets']),('cash_conversion',['profit_for_year'])]:
  if name not in h:continue
  small=h[den].gt(0)&h[den].lt(.001*h.total_assets.abs(),axis=0)
  diag.append([label,name,len(h),h[name].notna().sum(),h[den].le(0).any(axis=1).sum(),h[den].isna().any(axis=1).sum(),(small.any(axis=1)&h[name].notna()).sum()])
save(pd.DataFrame(diag,columns='sample feature total available nonpositive missing_denominator small_available'.split()),'denominator_review')
patterns=df('scale_patterns')
save(patterns.groupby(['statement','scale']).agg(events=('symbol','size'),companies=('symbol','nunique'),multi_field_jumps=('moving_fields','count')).reset_index(),'unit_scale_counts')
v=df('source_verification')
assert (v.apply(lambda r:sha(E/r.artifact)==r.sha256,axis=1)).all()
v['sample']=np.select([v.symbol.isin(['GODREJAGRO','KRBL','VIPIND','RALLIS','NEWGEN']),v.symbol.isin(['GLAND','INDIGO']),v.symbol.isin(['TCS','HINDUNILVR'])],['expanded','scale','control'],'case')
v['industry']=v.symbol.map(m.Industry)
for k in ['A','B','C']:v[k]=v.set_index(key).index.isin(sample_keys[k])
save(v,'source_verification')
save(v.groupby(['sample','industry','symbol','vintage','old_status','result'],dropna=False).size().rename('cells').reset_index(),'strata')
summary['expanded_own']=v[(v['sample']=='expanded')&v.vintage.eq('own')].result.value_counts().to_dict()
summary['quality_B_checks']=v[v.B].groupby(['vintage','result']).size().unstack(fill_value=0).T.to_dict()
summary['source_vintages']=v.groupby('vintage').size().to_dict()
summary['verified_industries']=v.industry.nunique()
summary['control_mismatches']=v[v.old_status.eq('pass')&v.result.eq('mismatch')][['symbol','fy_end_year','field']].to_dict('records')
# Concentration and overlap with the old snapshot
old=pd.read_csv(R.parent/'samples/candidate_mvp_sample.csv');old['fy_end_year']=old.fy.str[-4:].astype(int)
summary['old_overlap']={k:len(set(old.set_index(key).index)&keys) for k,keys in sample_keys.items()}
summary['b_cluster']=b.groupby('symbol').size().value_counts().sort_index().to_dict()
summary['five_min_history_loss']=len(b)-len(b[b.groupby('symbol').symbol.transform('size').ge(5)])
summary['old_both_pass_b']=int(summary['B']['prior_both_pass'])
summary['raw_commit']='51a6909436220536e7aedf91bcf1d3624b80776c'
summary['license']='PhdSatyam/Phddata CC BY 4.0. Separate exchange and issuer terms.'
assert sha(R/'correction_ledger.csv')==summary['ledger']
assert sha(R/'correction_ledger_part2.csv')==summary['ledger_part2']
both_ledgers=pd.concat([df('correction_ledger'),df('correction_ledger_part2')])
assert len(both_ledgers)==summary['scale']['corrections'] and not both_ledgers.duplicated(key+['field']).any()
assert df('correction_ledger').duplicated(key+['field']).sum()==0
assert not df('samples/dataset_C').filter(like='_later').any().any()
# Confirm original inventory bytes remain identical including the exchange snapshot.
unchanged=0
for row in pd.read_csv(R.parent/'reports/manifest.csv').itertuples():
 f=R.parents[1]/row.path
 assert f.stat().st_size==row.bytes
 if f.suffix in ['.gz','.csv'] or f.name in ['companies.json','downloads.json']:assert sha(f)==row.sha256
 unchanged+=1
summary['raw_files_size_checked']=unchanged
(R/'summary.json').write_text(json.dumps(summary,indent=2,default=lambda x:x.item()))
print('Verified all output keys, evidence hashes, ledger and raw sizes.')
print(sensitivity.query("basis=='standalone' and min_history in [1,5]").to_string(index=False))
