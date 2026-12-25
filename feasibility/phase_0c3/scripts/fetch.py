from pathlib import Path
import requests,hashlib,datetime,sys,json,concurrent.futures
root=Path(__file__).resolve().parents[1]
def get(pair):
 key,url=pair
 p=root/'evidence'/(key+'.pdf')
 status='downloaded'
 try:
  if p.exists():status='cached'
  else:
   with requests.get(url,timeout=(6,20),stream=True) as r:
    r.raise_for_status()
    buf=bytearray()
    for block in r.iter_content(65536):
     buf.extend(block)
     if len(buf)>55000000:raise ValueError('oversize')
    if b'%PDF' not in buf[:500]:raise ValueError('not_pdf')
    p.write_bytes(buf)
 except Exception as e:status=type(e).__name__+' '+str(getattr(getattr(e,'response',None),'status_code',''))
 print(key,status,flush=True)
 return dict(key=key,url=url,status=status,date=str(datetime.date.today()),sha256=hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else '')
batch=sys.argv[1]
urls=json.loads((root/'scripts'/(batch+'.json')).read_text(encoding='utf-8-sig'))
with concurrent.futures.ThreadPoolExecutor(4) as pool:
 out=list(pool.map(get,urls.items()))
(root/'evidence'/(batch+'.json')).write_text(json.dumps(out,indent=2))
