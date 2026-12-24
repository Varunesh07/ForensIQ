from data import *
def inventory(files):
 return pd.DataFrame([dict(file=p.relative_to(R).as_posix(),bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(files)])
if __name__=='__main__':
 if 'final' in sys.argv:
  ps=[p for p in R.rglob('*') if p.is_file() and p!=R/'manifest.csv' and '__pycache__' not in p.parts and not p.name.startswith('fontlist')]
  inventory(ps).to_csv(R/'manifest.csv',index=False)
  for t in read(R/'manifest.csv').itertuples():assert sha(R/t.file)==t.sha256
  for t in read(R/'prior_sources.csv').itertuples():assert sha(R.parent/t.file)==t.sha256
  print(len(ps),'delivery files and all prior inputs verified')
 else:
  inventory([p for d in (D,O,R/'figures') for p in d.glob('*') if p.is_file() and p.name not in ['output_hashes.csv','test_results.txt']]).to_csv(O/'output_hashes.csv',index=False)

