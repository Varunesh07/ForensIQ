from base import *
import pymupdf as pdf,re,unicodedata
for p in E.glob('*.pdf'):
 f=p.with_suffix('.txt')
 if f.exists():continue
 doc=pdf.open(p)
 pages=[]
 for j,page in enumerate(doc):
  s=unicodedata.normalize('NFKC',' '.join(page.get_text().split()))
  hits=re.findall(r'.{0,5}(?:total assets|revenue from operations|profit.{0,16}for the (?:year|period)|net cash.{0,42}operating activit|net cash.{0,25}operating activit).{0,48}',s,re.I)
  if hits:
   pages.append(str(j+1)+' '+s[:82]+' || '+' ; '.join(hits[:6]))
 f.write_text('\n'.join(pages),encoding='utf8')
