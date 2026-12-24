from base import *
import requests,concurrent.futures
def get(item):
 key,url=item
 p=E/(key+'.pdf')
 try:
  if not p.exists():
   r=requests.get(url,timeout=24)
   r.raise_for_status()
   if b'%PDF' not in r.content[:300]:return key,'not PDF'
   p.write_bytes(r.content)
  return key,sha(p)
 except Exception as e:return key,str(e)
if __name__=='__main__':
 batch=sys.argv[1]
 urls=json.loads((E/(batch+'.json')).read_text(encoding='utf-8-sig'))
 with concurrent.futures.ThreadPoolExecutor(4) as pool:
  results=dict(pool.map(get,urls.items()))
 (E/(batch+'_log.json')).write_text(json.dumps(results,indent=2))
