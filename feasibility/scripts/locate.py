import requests,concurrent.futures,json
from pathlib import Path
p=Path('data/interim')
def fetch(s):
 u='https://www.nseindia.com/api/annual-reports?index=equities&symbol='+s
 try:
  r=requests.get(u,timeout=12)
  status=str(r.status_code)+' '+r.headers.get('Content-Type','')
  if r.ok:(p/(s+'.json')).write_bytes(r.content)
 except Exception as e:status=str(e)
 return [s,u,status]
with concurrent.futures.ThreadPoolExecutor(3) as pool:
 (p/'lookup.json').write_text(json.dumps(list(pool.map(fetch,'INFY TCS WIPRO MARUTI CIPLA SHREECEM TRIDENT BRITANNIA SUNPHARMA VTL BSOFT CEATLTD'.split()))))
