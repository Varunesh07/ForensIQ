from base import *
# Manual statement transcriptions. Key, unit, BS page/assets, PL page/sales/PAT, CF page/CFO.
transcripts="""CERA2021 lakh 49 128306.45 50 120170.67
CERA2022 lakh 62 142749.42 63 144175.57 14935.98 65 9784.61
CERA2023 lakh 70 165562.62 71 179619.15 20965.58 73 15646.86
DABUR2019 crore 130 5578.78 131 6273.19
DABUR2020 crore 204 6100.11 205 6309.80 1170.35 206 1154.77
DABUR2021 crore 228 7504.16 229 7184.73 1381.89 230 1704.17
DABUR2023 crore 272 9352.44 273 8684.35
DABUR2024 crore 322 10532.81 323 9135.60 1509.21 324 1653.33
DABUR2025 crore 252 11005.47 253 9070.71 1403.22 254 1622.97
TECHM2023 million 342 360352 343 426573
TECHM2024 million 336 346637 337 420993 21286 338 50053
TECHM2025 million 432 361813 433 446172 35061 434 42931
SUVEN2023 lakh 110 86044.28 111 1353.92
SUVEN2024 lakh 59 85148.34 59 1169.29 -800.83 60 -2056.30
SUVEN2025 lakh 61 80889.21 61 665.58 -4707.98 62 -4739.07
SUBROS2022 lakh 63 150441.97 64 223864.30
SUBROS2023 lakh 78 154288.89 79 280628.17 4808.56 81 14061.19
SUBROS2024 lakh 7 165097 6 307057 9766 8 16500
DMART2023 crore 5 18243.60 4 41833.25
DMART2024 crore 5 21566.12 4 49532.95 2694.92 6 2743.02
DMART2025 crore 136 24891.47 137 57789.81 2927.18 138 2597.31
INDHOTEL2025 crore 109 13908.93 109 4916.54 1413.23 110 1517.15
MARICO2023 crore 178 5089 178 7478
EMAMILTD2022 lakh 129 282588.73 130 286687.46
EMAMILTD2024 lakh 181 284666.91 182 292157.05 69338.63 185 73979.56
NETWEB2025 million 95 8933.60 95 11490.21 1144.75 96 -132.11 6124.68 7240.75
NETWEBresults2026 million 7 22549.28 6 21835.63 2058.16 8 1714.92 8922.09 11490.21
MSTCLTD2026 lakh 142 202733.38 143 36965.66 22168.87 145 -2779.42 213177.52 31095.96
GRSE2024 lakh 148 1025190.91 149 359264.23 35726.77 150 -70689.34 1077593.28 256114.51
SONATSOFTW2025 lakh 200 102449 201 99131 21377 202 -2133 95282 95030
ASTRAMICRO2025 lakh 172 183341.73 173 104423.39 14338.54 174 -9893.82 146612.25 90425.73
LLOYDSENGG2026 crore 22 2023.90 21 1052.22 118.27 23 -334.29 887.53 755.78
UNOMINDA2026 crore 9 10251.14 8 14699.65 971.69 10 1398.66 8902.04 12455.66
TIPSMUSIC2024 lakh 110 33886.65 111 24158.07 12716.70 112 23295.24
"""
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
manifest={}
for f in E.glob('*_log.json'):
 log=read(f)
 for k,url in read(E/f.name.replace('_log','')).items():
  path=E/(k+'.pdf')
  if path.exists():assert sha(path)==log[k]
  manifest[k]=dict(key=k,url=url,sha256=log[k] if path.exists() else '',blocker='' if path.exists() else log[k])
save(list(manifest.values()),'evidence_manifest')
src={}
for line in transcripts.strip().splitlines():
 k,u,*v=line.split()
 for field,j,h in [(A,0,1),(V,2,3),(N,2,4),(C,5,6),('prev_assets',0,7),('prev_sales',2,8)]:
  if h>=len(v) or v[h]=='-':continue
  src[k,field]=u,int(v[j]),v[h]
web={}
for j,r in enumerate(read(E/'web.json')):
 key=r['key']
 url,page=r['link'].split('#page=')
 ref='web'+str(j)
 manifest[ref]=dict(key=key,url=url,sha256='',blocker='',mode='indexed filing extract only',locator=r['link'])
 for col,val in zip(inputs,r['values'].split()):
  if val=='-':continue
  src[key,col]=r['unit'],int(page),val
  web[key,col]=ref
save(list(manifest.values()),'evidence_manifest')
b=matrix()
def audit(ids,real=False):
 rows=[]
 for i in ids:
  a=b.loc[i]
  for field in inputs:
   lag=field.startswith('prev')
   k=a.symbol+str(a[Y]-int(lag))
   c={'prev_sales':V,'prev_assets':A}.get(field,field)
   typ='original'
   if real and lag and (k,c) not in src:
    k=i.replace('_','');c=field;typ='comparative'
   if k=='NETWEB2026':k='NETWEBresults2026'
   if k=='TIPSMUSIC2024':typ='FY25 comparative only'
   if k=='E2E2025' and c in [V,N,'prev_sales']:typ='reproduced FY25 statement in later filing'
   d=manifest.get(web.get((k,c),k),dict(key=k,blocker='original edition not located'))
   row=dict(id=i,field=field,dataset_crore=a[field],basis=a.basis,edition=typ,result='unverified',**d)
   if (k,c) in src:
    u,p,val=src[k,c]
    scale={'million':10,'lakh':100,'crore':1}[u]
    tol=.5*10**(-len(val.partition('.')[2]))/scale
    diff=a[field]-float(val)/scale
    row.update(unit=u,page=p,printed=val,difference_crore=diff,tolerance=tol,result='match' if abs(diff)<=tol+1e-8 else 'mismatch',blocker='')
   elif not row['blocker']:row['blocker']='no confirmed statement line in retrieved document'
   rows.append(row)
 return pd.DataFrame(rows)
sel=pd.read_csv(R/'verification_selection.csv')
t=audit(sel.symbol+'_'+sel[Y].astype(str))
save(t,'verification_sample')
w=audit(pd.read_csv(R/'masked_cases.csv').id,True)
save(w,'case_cells')
for x in [t,w]:
 print(x.result.value_counts(),x.loc[x.result.eq('mismatch'),['id','field','dataset_crore','printed']])

save(audit(['ITC_2026']).iloc[:2],'targeted_followup')
save(pd.DataFrame([dict(id=i,field=f,prior_as_filed=b.at[i,f],later_comparative=v,original_growth=b.at[i,g],rebased_growth=b.at[i,c]/v-1,source=k,page=p,url=manifest[k]['url']) for i,f,v,g,c,k,p in [
 ('TECHM_2025','prev_sales',42699.9,'sales_growth',V,'TECHM2025',486),
 ('TECHM_2025','prev_assets',34691.7,'asset_growth',A,'TECHM2025',484),
 ('NETWEB_2026','prev_assets',892.209,'asset_growth',A,'NETWEBresults2026',7),
 ('ITC_2025','prev_sales',67292.60,'sales_growth',V,'web0',159),
 ('ITC_2026','prev_sales',74238.13,'sales_growth',V,'web33',4),
 ('DBREALTY_2024','prev_assets',4522.4314,'asset_growth',A,'web29',112)]]),'comparatives')
