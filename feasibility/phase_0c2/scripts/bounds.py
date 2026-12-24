"""Sensitivity only. A necessary subtotal constraint cannot establish full accounting consistency."""
from models import *
from sklearn.metrics import average_precision_score
x,_=datasets()
ids=read(D/'F5.csv').id
cells=read(C/'input_cells.csv')
eligible=cells[(cells.field=='total_current_assets')&cells.higher]
supported=set(eligible.symbol+'_'+eligible.year.astype(str))
out=[]
for design in ['time','firm']:
 tr=x[x.id.isin(ids)&(x[design]=='train')]
 z=simulate(x[x[design]=='test'],'test')
 z=z[z.id.isin(ids)&z.scenario.isin(['real','inventory','receivables'])].reset_index(drop=True)
 ok=z.id.isin(supported)&(z.inventories+z.trade_receivables<=z.total_current_assets+1e-9)
 real=z.scenario.eq('real')
 controls=z[real&ok].index
 for variant,fs in [('base',core),('F5',sets['F5'])]:
  for name in ['Zmax','IF_signed']:
   score=statistical(tr,z,fs,name)[0] if name=='Zmax' else ml(tr,z,fs,name)[0]
   for (scenario,l,t),v in z[~real].groupby(['scenario','level','trial']):
    ix=v[ok.loc[v.index]].index
    if not len(ix):continue
    ap=average_precision_score(np.r_[np.zeros(len(controls)),np.ones(len(ix))],np.r_[score[controls],score[ix]])
    out.append(dict(design=design,model=name,variant=variant,scenario=scenario,level=l,trial=t,ap=ap,controls=len(controls),selected=len(v),retained=len(ix)))
save(out,'working_capital_bounds')
print(pd.DataFrame(out).groupby(['design','model','variant']).agg({'ap':'mean','selected':'sum','retained':'sum'}))

