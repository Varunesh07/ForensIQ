from pathlib import Path
import json,requests,concurrent.futures,hashlib
p=Path(__file__).resolve().parents[1]/'evidence'
urls=json.loads((p/'urls.json').read_text(encoding='utf-8-sig'))
for k,v in dict(equity='equities/EQUITY_L',micro='indices/ind_niftymicrocap250_list',total='indices/ind_niftytotalmarket_list').items():urls[k]='https://archives.nseindia.com/content/'+v+'.csv'
def fetch(k):
 f=p/(k+('.csv' if k in ['equity','micro','total'] else '.pdf'))
 try:
  if not f.exists():
   r=requests.get(urls[k],timeout=18)
   r.raise_for_status()
   if f.suffix=='.pdf' and not r.content.startswith(b'%PDF'):return k,'non PDF response'
   f.write_bytes(r.content)
  return k,hashlib.sha256(f.read_bytes()).hexdigest()
 except Exception as e:return k,str(e)
with concurrent.futures.ThreadPoolExecutor(4) as pool:
 (p/'download_log.json').write_text(json.dumps(dict(pool.map(fetch,urls)),indent=2))
