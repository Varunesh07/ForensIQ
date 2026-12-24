from pathlib import Path
import json,pandas as pd
R=Path('feasibility/reports')
P=Path('data/raw/Phddata')
summary=json.loads((R/'summary.json').read_text())
d=pd.read_csv(P/'downloads/fin_core_wide.csv.gz',low_memory=False)
t=pd.read_csv(P/'downloads/fin_tidy.csv.gz')
meta=pd.read_json(P/'data/companies.json').set_index('s')
k=['symbol','basis','fy_end_year']
core='total_assets revenue_from_operations profit_for_year cfo'.split()
c=pd.read_csv(R.parent/'samples/candidate_mvp_sample.csv')
c['fy_end_year']=c.fy.str[-4:].astype(int)
a=pd.read_csv(R/'annual_report_verification.csv')
summary['verification']={'years':a.groupby(['symbol','fy']).ngroups,'firms':a.symbol.nunique(),'results':pd.crosstab(a.evidence,a.result).T.to_dict()}
summary['candidate_mismatches']=len(c.merge(a[a.result.eq('mismatch')],on=['symbol','fy','basis']))
summary['candidate_extreme']=int(c.extreme.sum())
summary['candidate_future_either']=int((c.future|c.prior_future.eq(1)).sum())
summary['candidate_placeholder_names']=int(c.loc[c.name.str.lower().eq('entity'),'symbol'].nunique())
summary['candidate_manual']=int(c.status.eq('manual').sum())
summary['candidate_years']=c.groupby('fy').size().to_dict()
summary['validation_sample']=a.drop_duplicates(['symbol','fy','basis']).validation.value_counts().to_dict()
notes=d.set_index(['symbol','basis','fy']).xyear_notes
a['notes']=a.set_index(['symbol','basis','fy']).index.map(notes)
a['field_from_future']=[bool(isinstance(z,str) and ('source_report:' in z or any(i+f in z.split(';') for i in ['filled_from_next_prior:','replaced_from_next_prior:']))) for f,z in zip(a.field,a.notes)]
a.drop(columns='notes').to_csv(R/'annual_report_verification.csv',index=False)
out=[]
valid=d.period_type.eq('fiscal')&~d.duplicated(k,False)&d.fy_end_year.eq(d.fy.str[:4].astype(int)+1)
for field in core:
 x=d[valid].merge(t[t.field.eq(field)],on=k,validate='1:1').dropna(subset=[field])
 x['different']=(x[field]-x.value_crore_or_as_printed).abs()>1e-6
 x['kind']=x.symbol.map(meta.k)
 for g,b in list(x.groupby('kind'))+[('candidate',x.merge(c[k],on=k))]:
  if g=='candidate' and b.different.any(): print(b[b.different][k+[field,'value_crore_or_as_printed','qc_flags']].to_string(index=False))
  out.append([field,g,len(b),int(b.different.sum())])
pd.DataFrame(out,columns=['field','kind','overlap','different']).to_csv(R/'format_comparison.csv',index=False)
summary['future_exposed_firms']=int(c[c.future].symbol.nunique())
summary['strict_firms']=int(c[c.both_pass&c.fixed10].symbol.nunique())
summary['extreme_sample']=int(a[a.extreme].drop_duplicates(['symbol','fy']).shape[0])
summary['extreme_candidate']=int(c.extreme.sum())
summary['anchor_status']=pd.crosstab(c.status,c.prior_status).to_dict()
summary['eligibility_by_year']=c.groupby('fy').both_pass.sum().to_dict()
summary['brsr_files']=len(list((P/'data/c').glob('*.json')))
summary['financial_files']=len(list((P/'data/f').glob('*.json')))
summary['brsr_index_firms']=int(meta.y.str.len().gt(0).sum())
summary['brsr_years']=int(meta.y.str.len().sum())
summary['fiscal_complete']=int(d.loc[valid,core].notna().all(axis=1).sum())
assert len(c)==summary['candidate'] and not c.duplicated(k).any()
assert c.n_features.min()>=10 and c.basis.eq('standalone').all()
assert sum(summary[x] for x in ['manual','pass','unusable'])==len(d)
assert not a.duplicated(['symbol','basis','fy','field']).any()
summary['size_variance']={f:(n,(P/'downloads'/f).stat().st_size) for f,n in json.loads((P/'data/downloads.json').read_text()).items() if (P/'downloads'/f).stat().st_size!=n}
(R/'summary.json').write_text(json.dumps(summary,indent=2))
print(json.dumps(summary)[-1350:])

quality=pd.read_csv(R/'data_quality_summary.csv')
quality=quality[~quality.check.str.startswith('status_')]
for name,n in d.merge(pd.read_csv(R/'triage.csv'),on=['symbol','basis','fy']).status.value_counts().items():
 quality.loc[len(quality)]=['status_'+name,len(d),int(n),0]
quality.to_csv(R/'data_quality_summary.csv',index=False)
assert not summary['candidate_mismatches']
assert all(c.groupby('symbol').size()>=5)
assert a[a.result.eq('mismatch')].shape[0]==4
assert len(pd.read_csv(R/'financial_feature_feasibility.csv'))==20
assert len(pd.read_csv(R/'manifest.csv'))>2500
for f in ['missing','coverage','industry','distributions']:
 assert (R.parent/'figures'/(f+'.png')).stat().st_size>1000
print('Checks passed')
