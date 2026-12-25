from pathlib import Path
import pymupdf as pdf,re,sys
import unicodedata
sys.stdout.reconfigure(encoding='ascii',errors='replace')
R=Path(__file__).resolve().parents[1]
for arg in sys.argv[1:]:
 key,pages=arg.split(':')
 p=R/'evidence'/(key+'.pdf')
 if not p.exists():p=R.parent/'phase_0b/evidence'/(key+'.pdf')
 doc=pdf.open(p)
 for i in map(int,pages.split(',')):
  page=doc[i-1]
  lines=page.get_text('text',sort=True).splitlines()
  print(key,i)
  for j,line in enumerate(lines):
   line=unicodedata.normalize('NFKC',' '.join(line.split()))
   if re.search(r'trade receiv|inventor|total assets|revenue from operations|profit.*(year|period)|net cash.*operat|standalone.*(balance|profit|cash)|in (?:lak|million|crore)|total current (?:assets|liabilities)',line,re.I) and len(line)<240:print(line[:190])
