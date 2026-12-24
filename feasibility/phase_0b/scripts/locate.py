from base import *
import re
for p in sorted(E.glob('*.txt')):
 lines=p.read_text(encoding='utf8').replace(',','').splitlines()
 def find(rx):
  res=[]
  for l in lines:
   for m in re.finditer(rx,l,re.I):
    a=l[m.end():][:48]
    if re.search(r'[0-9]',a):res.append(l.split()[0]+' '+a[:31])
  return res
 print(p.stem,[(find(rx)[:3]) for rx in [r'Total assets (?=[0-9])',r'revenue from operations (?=[0-9])',r'net cash.{0,34}?operating activities']])
