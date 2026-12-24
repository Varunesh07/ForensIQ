"""Run from repository root. Never overwrite a source snapshot."""
from pathlib import Path
import subprocess,requests,hashlib
p=Path('data/raw')
for f in ['data/raw','data/interim','feasibility/reports','feasibility/figures','feasibility/samples']:
 Path(f).mkdir(exist_ok=True,parents=True)
sha='51a6909436220536e7aedf91bcf1d3624b80776c'
repo=p/'Phddata'
if not repo.exists():
 subprocess.run(['git','init',str(repo)],check=True)
 subprocess.run(['git','-C',str(repo),'fetch','--depth=1','https://github.com/PhdSatyam/Phddata',sha],check=True)
 subprocess.run(['git','-C',str(repo),'checkout','--detach',sha],check=True)
assert subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True).strip()==sha
assert not subprocess.check_output(['git','-C',str(repo),'status','--porcelain'])
n=p/'nse.csv'
if not n.exists():
 r=requests.get('https://archives.nseindia.com/content/indices/ind_nifty500list.csv',timeout=30)
 r.raise_for_status()
 n.write_bytes(r.content)
assert hashlib.sha256(n.read_bytes()).hexdigest()=='f010a10a22caf7cf7fbf7c61fa75a50976b568e0f5cea1bb485744aa1d818c23','Index has changed. Restore the archived snapshot for exact replication.'
