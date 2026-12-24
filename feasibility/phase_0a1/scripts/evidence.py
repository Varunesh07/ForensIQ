"""Manual transcription, one-based pages in the linked editions. No inferred scale corrections."""
from pathlib import Path
import pandas as pd,numpy as np,json,hashlib,io
R=Path(__file__).resolve().parents[1]
E=R/'evidence'
P=R.parents[1]/'data/raw'
U=json.loads((E/'urls.json').read_text(encoding='utf-8-sig'))
sha=lambda b:hashlib.sha256(b).hexdigest()
def immutable(f,b):
 if not f.exists():f.write_bytes(b)
 if f.read_bytes()!=b:raise RuntimeError('Evidence changed, create a new version '+str(f))
def save(x,name):x.to_csv(R/(name+'.csv'),index=False)
K=['symbol','basis','fy_end_year']
d=pd.read_csv(P/'Phddata/downloads/fin_core_wide.csv.gz',low_memory=False).sort_values(K).reset_index(drop=True)
old=pd.read_csv(R.parent/'reports/triage.csv')
d=d.merge(old,on=['symbol','basis','fy'],validate='1:1')
rev='revenue_from_operations';pat='profit_for_year';tr='trade_receivables';assets='total_assets';inv='inventories'
# Semantic field, printed amount, source edition and exact excerpt fragment
rows=[]
def read(doc,s,y,end,page,unit,values,excerpt):
 for k,v in values.items():
  a=d[(d.symbol==s)&d.fy_end_year.eq(y)&d.basis.eq('standalone')].iloc[0]
  orig=a[k];reported=round(v*dict(million=.1,lakh=.01,crore=1)[unit],7)
  result='absent' if pd.isna(orig) else 'match' if abs(orig-reported)<1e-6 else 'mismatch'
  rows.append(dict(symbol=s,basis='standalone',fy_end_year=y,field=k,dataset=orig,printed=v,unit=unit,reported_crore=reported,difference=round(orig-reported,7),result=result,report_end=end,vintage='own' if y==end else 'comparative',page=page,url=U[doc],excerpt=excerpt,edition=doc,manual=True,old_status=a.status,flags=a.qc_flags))
def pair(doc,s,y,page,unit,values,excerpt):
 for j in (0,1):read(doc,s,y-j,y,page,unit,{k:v[j] for k,v in values.items()},excerpt)
pair('BHARATFORG','BHARATFORG',2019,50,'million',{tr:[22583.59,17908.03]},'Current | Total')
read('BF18','BHARATFORG',2018,2018,32,'million',{tr:17908.03},'Trade receivables')
pair('CAPLIPOINT','CAPLIPOINT',2018,96,'lakh',{tr:[8635.31,320.56],assets:[41080.23,31706.51],inv:[2845.56,2229.49]},'Current Assets | Trade Receivables')
read('CAP17','CAPLIPOINT',2017,2017,84,'lakh',{tr:320.59},'Trade Receivables')
pair('CAPLIPOINT','CAPLIPOINT',2018,97,'lakh',{rev:[42657.39,34154.93],pat:[10231.09,7031.70]},'Profit After Tax for the Year')
pair('CAPLIPOINT','CAPLIPOINT',2018,99,'lakh',{'cfo':[2062.68,5549]},'Operating activities')
pair('ASHOKLEY','ASHOKLEY',2023,3,'crore',{tr:[4062.08,3096.35],assets:[22591.63,20333.78],inv:[2774.48,2075.20]},'Current assets | Trade receivables')
pair('ASHOKLEY','ASHOKLEY',2023,2,'crore',{rev:[36144.14,21688.29],pat:[1380.11,541.83]},'Revenue from operations')
read('ASHOKLEY','ASHOKLEY',2023,2023,4,'crore',{'cfo':2136.01},'Net cash from operating activities')
pair('DRREDDY','DRREDDY',2020,114,'million',{tr:[46387,37177],assets:[194758,162475],inv:[21904,20156]},'Trade receivables 2.5 B')
read('DR19','DRREDDY',2019,2019,140,'million',{tr:37177},'Current 37,177')
pair('DRREDDY','DRREDDY',2020,115,'million',{rev:[118504,106255],pat:[29377,12773]},'Profit for the year')
pair('DRREDDY','DRREDDY',2020,118,'million',{'cfo':[18392,27621]},'Net cash from operating activities')
pair('COFORGE','COFORGE',2026,16,'million',{tr:[24623,14470]},'Current assets | Trade receivables')
pair('BIOCON','BIOCON',2023,183,'million',{rev:[19929,17382],pat:[28484,861]},'Profit for the year')
read('BIOCON','BIOCON',2023,2023,183,'million',{'exceptional_items':28628},'Syngene stake sale')
pair('BIOCON','BIOCON',2023,286,'million',{assets:[130299,88690],tr:[6580,7006],inv:[5601,5415]},'TOTAL ASSETS')
pair('BIOCON','BIOCON',2023,289,'million',{'cfo':[2193,476]},'operating activities')
read('TATACHEM','TATACHEM',2020,2020,63,'crore',{rev:2920.29,pat:6840.22,'profit_discontinued_ops':6168.4},'Profit for the year | Discontinued Operations')
read('TATACHEM','TATACHEM',2020,2020,152,'crore',{'profit_continuing_ops':671.82},'Standalone')
pair('GLAND25','GLAND',2025,108,'million',{assets:[104216.19,95410.89],rev:[41161.49,41674.28],pat:[10897.53,10433.25],inv:[12542.33,12602.07],tr:[11428.99,11714.02]},'Revenue from operations')
for y,nums in [(2025,[10736.73,15781.98,-3395.44,-1351.09]),(2026,[11352.33,-955.57,-3161.83,-2179.33])]:
 read('GLAND'+str(y)[2:],'GLAND',y,y,109 if y==2025 else 7,'million',dict(zip(['cfo','cfi','cff','capex'],nums)),'Net cash generated from operating activities')
pair('INDIGO','INDIGO',2020,106,'million',{'cfo':[69433.01,31599.97]},'Net cash generated from operating activities')
pair('IND19','INDIGO',2019,102,'million',{'cfo':[31599.97,39031.04]},'operating activities')
v=pd.DataFrame(rows)
for doc,g in v.groupby('edition'):
 f=E/(doc+'.pdf')
 if not f.exists():
  f=E/(doc+'_transcription.csv')
  immutable(f,g[['url','page','excerpt','field','printed','unit','fy_end_year']].to_csv(index=False).encode())
 v.loc[g.index,'artifact']=f.name
 v.loc[g.index,'sha256']=sha(f.read_bytes())
save(v,'source_verification')
save(v.groupby(['symbol','field','vintage','old_status','result']).size().rename('n').reset_index(),'verification_groups')
fix=v.sort_values('report_end').drop_duplicates(K+['field']).query("result=='mismatch'").copy()
fix=fix[(fix.vintage=='own')|fix.field.eq(tr)|fix.symbol.eq('INDIGO')]
fix['reason']=np.select([fix.field.eq(tr),fix.symbol.isin(['GLAND','INDIGO']),fix.symbol.eq('TATACHEM')],['current bucket rather than noncurrent','printed INR million','discontinued profit selected instead of total'],'wrong year column')
fix['confidence']=np.where(fix.vintage.eq('own'),'high for linked edition','comparative only')
fix['affected']=fix.field.map({tr:'receivables_growth receivable_days days_change tr_gap',assets:'ROA asset_growth accruals ocf_assets',inv:'inventory_growth stock_gap',pat:'net_margin ROA ROE cash_conversion accruals','cfo':'ocf_margin cash_conversion accruals fcf_margin ocf_assets','capex':'fcf_margin'}).fillna('cash reconciliation or profit scope')
immutable(R/'correction_ledger.csv',fix.to_csv(index=False).encode())
immutable(R/'ledger.sha256',(sha((R/'correction_ledger.csv').read_bytes())+'  correction_ledger.csv\n').encode())
cases=[]
for s,y,expl in [('BHARATFORG',2019,'FY18 noncurrent 233.77 million used as base. FY19 current matches note 12.'),('CAPLIPOINT',2018,'Small original base 320.59 lakh. Ind AS adoption p101. Comparative 320.56. Balance sheet assets and inventory use wrong year. Consolidated narrative cannot explain standalone growth.'),('ASHOKLEY',2023,'Both amounts are noncurrent balances 0.03 and 0.63 crore.'),('DRREDDY',2020,'Noncurrent 113 and 1737 million. FY19 note identifies out-licensing.'),('COFORGE',2026,'Noncurrent 772 and 7622 million. Cigniti merger p18 note 5 restates FY25 from July 2024. Only this comparative is commensurate.'),('BIOCON',2023,'Syngene stake sale gain 28628 million boosts group parent PAT. Retain event flag.'),('TATACHEM',2020,'Consumer products demerger. Discontinued profit 6168.40 substituted for PAT. Continuing PAT 671.82. Total PAT divided by continuing sales has mismatched scope.')]:
 z=v[(v.symbol==s)&v.report_end.eq(y)]
 k=tr if s not in ['BIOCON','TATACHEM'] else pat
 b=z[z.field.eq(k)&z.fy_end_year.eq(y)].iloc[0]
 a=z[z.field.eq(tr)&z.fy_end_year.eq(y-1) if k==tr else z.field.eq(rev)].iloc[0]
 cases.append(dict(symbol=s,end=y,basis='standalone',metric='current TR growth' if k==tr else 'PAT / operating sales',raw_num=b.dataset,raw_den=a.dataset,raw_pct=100*(b.dataset/a.dataset-int(k==tr)),source_num=b.reported_crore,source_den=a.reported_crore,source_pct=100*(b.reported_crore/a.reported_crore-int(k==tr)),classification={'CAPLIPOINT':'Financially valid but unusual','BIOCON':'Explained by a legitimate business event'}.get(s,'Confirmed extraction error'),explanation=expl,url=b.url,page=b.page,excerpt=b.excerpt,sha256=b.sha256))
save(pd.DataFrame(cases),'anomaly_case_investigations')
save(pd.DataFrame(cases).assign(source_unit='INR crore normalized',prior_evidence=['FY18 own and FY19 prior','FY17 original differs slightly from FY18 comparative used here','FY23 comparative','FY19 own and FY20 prior','restated comparative only','not required','not required'],economic_pct=[c['source_pct'] if c['symbol']!='TATACHEM' else 100*671.82/2920.29 for c in cases]),'anomaly_case_investigations')
print(v.groupby(['vintage','result']).size(),fix[['symbol','fy_end_year','field','dataset','reported_crore']].to_string(index=False))
