"""Rebuild 0C.2 in place with the current local interpreter."""
from pathlib import Path
import time,subprocess,os,sys
root=Path(__file__).resolve().parents[1]
env=os.environ.copy()
env.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',MPLCONFIGDIR=str(root/'logs'),PYTHONDONTWRITEBYTECODE='1')
start=time.perf_counter()
with (root/'logs/timings.txt').open('w') as log:
 for script in ['data','experiment','history','analyze','sensitivity','review','bounds','figures','integrity','test_research']:
  testing=script=='test_research'
  path=('tests/' if testing else 'scripts/')+script+'.py'
  output='results/test_results.txt' if testing else 'logs/'+('run' if script=='experiment' else script)+'.txt'
  now=time.perf_counter()
  with (root/output).open('w') as stream:
   subprocess.run([sys.executable,'-B','-u',path],cwd=root,env=env,stderr=subprocess.STDOUT,stdout=stream,check=True)
  print(script,round(time.perf_counter()-now,2),file=log,flush=True)
 print('total_seconds',round(time.perf_counter()-start,2),file=log)
subprocess.run([sys.executable,'-B','scripts/integrity.py','final'],cwd=root,env=env,check=True)

