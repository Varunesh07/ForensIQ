from base import *
import pymupdf as pdf,re
for i,row in pd.read_csv(R/'masked_cases.csv').iterrows():
 k=row.id.replace('_','')
 f=E/(k+'.pdf')
 if not f.exists():continue
 d=pdf.open(f)
 print(k,len(d),' '.join(d[0].get_text().split())[:66])
 for j,p in enumerate(d):
  s=' '.join(p.get_text().split()).replace(',','')
  for mult in [1,10,100]:
   hits=[]
   for c in [A,V,N,C,'prev_assets','prev_sales']:
    z=str(round(abs(row[c]*mult),5))
    m=re.search(r'(?<![\d.])'+re.escape(z)+r'0*(?!\d)',s)
    if m:hits.append(c[:3]+':'+s[m.start()-30:m.end()])
   if hits and (len(hits)>1 or any(w in s.lower() for w in ['cash flow','total assets','profit and loss','operating activities'])):
    print(j+1,mult,s[:32],'|'.join(hits))

