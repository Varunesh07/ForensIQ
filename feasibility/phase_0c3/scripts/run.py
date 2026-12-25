"""Offline rebuild of derived tables. Never contacts issuers."""
import os,sys,subprocess,time,hashlib,csv
from pathlib import Path
root=Path(__file__).resolve().parents[1]
env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',MPLCONFIGDIR=str(root/'logs'),PYTHONUTF8='1')
(root/'logs').mkdir(exist_ok=True)
(root/'figures').mkdir(exist_ok=True)
def manifest():
 paths=sorted(p for p in root.rglob('*') if p.is_file() and p!=root/'manifest.csv' and not set(p.parts)&{'__pycache__','logs'})
 with (root/'manifest.csv').open('w',encoding='utf8',newline='') as stream:
  w=csv.writer(stream);w.writerow(['file','bytes','sha256'])
  for p in paths:w.writerow([p.relative_to(root).as_posix(),p.stat().st_size,hashlib.sha256(p.read_bytes()).hexdigest()])
if __name__=='__main__':
 if '--manifest-only' in sys.argv:manifest();sys.exit()
 start=time.perf_counter()
 with (root/'logs/rebuild.txt').open('w') as log:
  for script in ['verify','correction','finance','investigate','release']:
   subprocess.run([sys.executable,'-B','scripts/'+script+'.py'],cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
 with (root/'results/test_results.txt').open('w') as out:
  subprocess.run([sys.executable,'-B','tests/test_phase.py'],cwd=root,env=env,stdout=out,stderr=subprocess.STDOUT,check=True)
 print('Offline build and tests',round(time.perf_counter()-start,2),'seconds')
 manifest()
