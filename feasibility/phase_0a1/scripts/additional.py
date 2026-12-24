from pathlib import Path
import requests,json,concurrent.futures,hashlib
p=Path(__file__).resolve().parents[1]/'evidence'
urls=json.loads((p/'additional.json').read_text(encoding='utf-8-sig'))
def fetch(k):
 f=p/(k+'.pdf')
 try:
  if not f.exists():
   r=requests.get(urls[k],timeout=20)
   r.raise_for_status()
   if not r.content.startswith(b'%PDF'):return k,'non PDF'
   f.write_bytes(r.content)
  return k,hashlib.sha256(f.read_bytes()).hexdigest()
 except Exception as e:return k,str(e)
with concurrent.futures.ThreadPoolExecutor(3) as pool:
 (p/'additional_log.json').write_text(json.dumps(dict(pool.map(fetch,urls)),indent=2))
