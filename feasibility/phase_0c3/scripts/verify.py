from pathlib import Path
import hashlib,json,sys,datetime
import pandas as pd,numpy as np
R=Path(__file__).resolve().parents[1]
F=R.parent
B=F/'phase_0b'
C=F/'phase_0c2'
Q=F/'phase_0c1/results'
E=R/'evidence'
O=R/'results'
D=R/'datasets'
def read(p):return pd.read_csv(p,keep_default_na=False,na_values=[''])
def save(data,name,folder=O):pd.DataFrame(data).to_csv(folder/(name+'.csv'),index=False)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def js(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def dump(data,p):p.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf8')
def baseline():
 files=set()
 for path in [Q/'manifest.csv',C/'manifest.csv',B/'manifest.csv']:
  files.add(path)
  for row in read(path).to_dict('records'):
   p=path.parent/row.get('file',row.get('path'))
   assert sha(p)==row['sha256'],p
   files.add(p)
 files.update([Q.parent/'CHECKPOINT.md',F/'phase_0a1/revised_feature_dictionary.md',F/'phase_0a1/field_quality.csv.gz',B/'evidence_manifest.csv'])
 for t in cases.index:files.add(F.parent/'data/raw/Phddata/data/f'/(t.split('_')[0]+'.json'))
 save([dict(file=p.relative_to(F.parent).as_posix(),bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(files)],'prior_sources',R)
 for n in ['matrix','B5_PAT_v1']:
  assert sha(B/(n+'.csv'))==sha(C/'datasets'/(n+'.csv'))
 assert set(original.index)==set(corrected.index)==set(x.index) and len(x)==1082 and x.symbol.nunique()==335
 assert x.basis.eq('standalone').all()
 assert set(x.index[x.phase0b_pat_change])=={'ITC_2025','ITC_2026'}
 assert set(read(C/'results/feature_configurations.csv').config)==set('F'+str(i) for i in range(7))
 assert js(C/'summary.json')['tests_passed']==18
old=read(B/'evidence_manifest.csv')
x=read(Q/'extended.csv').set_index('id')
original=read(B/'matrix.csv').set_index('id')
corrected=read(B/'B5_PAT_v1.csv').set_index('id')
cases=read(C/'results/phase_0c3_candidate_cases.csv').set_index('id')
cells=read(Q/'input_cells.csv').set_index(['symbol','year','field'])
readings=pd.read_csv(E/'readings.txt',sep=' ',dtype=str,encoding='utf-8-sig').set_index('id')
editions=pd.read_csv(E/'editions.csv',dtype=str,keep_default_na=False).set_index('id')
web=js(E/'web_sources.json')|{'astra':'https://nsearchives.nseindia.com/corporate/ASTRAMICRO_26052026120501_OutcomeofBM.pdf'}
downloads=sum([js(E/(n+'.json')) for n in ['first','second','third']],[])
new={t['key']:t for t in downloads if t['status']=='downloaded'}
fields=['revenue_from_operations','revenue_from_operations','profit_for_year','total_assets','total_assets','cfo','trade_receivables','trade_receivables','inventories','inventories','total_current_assets','total_current_liabilities']
columns=readings.columns[5:]
assert len(columns)==len(fields)
def normalize(value,unit):
 factor={'rupee':10000000,'lakh':100,'million':10,'crore':1}[unit]
 return float(value)/factor,.5*10**(-len(value.partition('.')[2]))/factor
def source(t,r,prior=False):
 k=r.key;s,y=t.split('_')
 year=int(y)-int(prior)+int(k=='TIPSMUSIC2024')
 kind='annual report' if k not in ['astra','godrej','itc','websol','BBOX_2026','SONATSOFTW_2026','MRF_2026','NETWEBresults2026','DMART2024'] else 'audited results'
 meta=dict(key=k,symbol=s,fiscal_year=year,basis='standalone',document_type=kind,title=f'{s} FY{year} {kind}',pages=' '.join(dict.fromkeys([r.bs,r.pl]+([] if prior else [r.cf]))),unit=r.unit,
  publication_or_filing={'astra':'2026-05-26','itc':'2025-05-22','godrej':'2026-05-04','websol':'2025-05-15','BBOX_2026':'2026-05-26','MRF_2026':'2026-05-07','DMART2024':'2024-05-04','NETWEBresults2026':'2026-05-02','valor':'2024-09-06','turbine':'2024-08-17'}.get(k,'unknown'))
 names={'WEBELSOLAR':'Websol Energy System Limited','NAUKRI':'Info Edge (India) Limited','NETWEB':'Netweb Technologies India Limited'}
 issuer=names.get(s,js(F.parent/'data/raw/Phddata/data/f'/(s+'.json'))['name'])
 meta['issuer']=issuer
 meta['title']=f'{issuer} FY{year} {kind}'
 meta['context_pages']={'valor':'114,150','itc':'5','NETWEBresults2026':'9','TECHM2025':'481','E2E_2025':'110'}.get(k,'')
 if k in web:
  return dict(**meta,url=web[k],download_date='online review 2026-12-24',status='online filing read, no binary',sha256='',path='',transcript_hash=sha(E/'readings.txt'))
 if k in new:
  row=new[k];path=E/(k+'.pdf');status='new PDF';date=row['date']
 else:
  row=old[old.key==k].iloc[0];path=B/'evidence'/(k+'.pdf');status='reused PDF';date='unknown (0B archive)'
 assert sha(path)==row['sha256'],k
 return dict(**meta,url=row['url'],download_date=date,status=status,sha256=sha(path),path=path.relative_to(F).as_posix(),transcript_hash=sha(E/('editions.csv' if prior else 'readings.txt')))
def decision(t,j,a,v,tol,prior):
 if pd.isna(a):return 'absent in dataset','No extracted comparator; no automatic fill'
 if abs(a-v)<=tol+1e-8:return 'confirmed match','Within printed precision'
 if t.startswith('ASTRAMICRO') and j in [6,7]:return 'confirmed extraction error','Non-current line or dash taken instead of current trade line. FY26 balance p8 and FY25 p172'
 if t=='ITC_2025' and j==1:return 'reporting-scope mismatch','Hotels discontinued. Comparative recast, p5'
 if t=='TECHM_2025' and not prior:return 'restatement difference','Merger, note 35 p481'
 if t=='NETWEB_2026' and not prior:return 'restatement difference','Weighted-average inventory method p9'
 if t=='SUVEN_2025' and not prior:return 'comparative difference','One printed unit differs from own edition'
 if t=='DBREALTY_2024':return 'comparative difference','Prior assets differ; reconciliation unresolved'
 return 'unresolved difference','Recheck statement and edition'
def verify():
 manifest=[];comparisons=[]
 raw_table=read(F/'phase_0a1/field_quality.csv.gz')
 raw_table=raw_table[raw_table.basis=='standalone'].set_index(['symbol','fy_end_year','field'])
 for prior,table in [(False,readings),(True,editions)]:
  for t,r in table.iterrows():
   doc=source(t,r,prior);manifest.append(doc)
   s,y=t.split('_')
   for j,col in enumerate(columns):
    value=(r.get({1:'sales',4:'assets',7:'receivables',9:'inventory'}.get(j,''),'') if prior else r[col])
    if value in ['','-']:continue
    field=fields[j];fy=int(y)-int(j in (1,4,7,9))
    cell=cells.loc[(s,fy,field)]
    a=cell.phase0a1_value
    if field=='profit_for_year':a=corrected.loc[t,field]
    raw=raw_table.loc[(s,fy,field),'raw']
    v,tol=normalize(value,r.unit)
    status,note=decision(t,j,a,v,tol,prior)
    if t=='ITC_2025' and j==2:note='Earlier extraction used discontinued PAT only. F1 total confirmed p4'
    page=r.pl if j<3 else r.cf if j==5 else r.bs
    comparisons.append(dict(id=t,cell=f'{s}_{fy}_{field}',symbol=s,fy=fy,field=field,slot=col,basis='standalone',currency='INR',unit=r.unit,
     original_crore=raw,phase0a1_crore=cell.phase0a1_value,F1_or_0C1_crore=a,printed=value,normalized_crore=v,abs_difference=abs(v-a),relative_to_source=abs(v-a)/abs(v) if v else None,tolerance=tol,
     original_abs_difference=abs(v-raw),higher=cell.higher,later=cell.later,prior_verified=cell.verified,previously_corrected=cell.corrected,
     key=r.key,page=page,edition='own' if doc['fiscal_year']==fy else 'comparative',table='profit and loss' if j<3 else 'cash flows' if j==5 else 'balance sheet',
     result=status,explanation=note))
 docs=pd.DataFrame(manifest)
 save(docs,'evidence_manifest')
 save(downloads+[dict(key=r.key,url=r.url,status=r.status,date=r.download_date,sha256=r.sha256) for r in docs.itertuples() if r.key not in new],'source_acquisition_log')
 data=pd.DataFrame(comparisons)
 data['count_once']=~data.sort_values('edition',ascending=False).duplicated('cell').reindex(data.index)
 save(data,'financial_cell_comparisons')
 sample=list(cases.index)+[i for i in readings.index if i not in cases.index]
 results=[]
 for t in sample:
  for j,k in enumerate(columns):
   r=data[(data.id==t)&(data.slot==k)].sort_values('edition',ascending=False)
   row=dict(id=t,selection=cases.loc[t,'reason'] if t in cases.index else 'supplement',slot=k,industry=x.loc[t,'industry'],assets=corrected.loc[t,'total_assets'],status=x.loc[t,'status'])
   if len(r):row.update(r.iloc[0].to_dict())
   else:row.update(result='source unavailable' if t not in readings.index else 'unverified',field=fields[j],explanation='No reliable line transcribed. Do not infer zero.')
   results.append(row)
 save(results,'source_verification')
 save(data[data.result!='confirmed match'],'data_quality_issues')
 print(docs.groupby(['status','document_type']).size())
 print(data[data.count_once].result.value_counts(),len(data),data.cell.nunique(),len(data[['symbol','fy']].drop_duplicates()))
if __name__=='__main__':baseline();verify()
