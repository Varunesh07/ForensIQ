from base import *
r=pd.read_csv(R/'real_anomaly_rankings.csv')
r=r[r.design.eq('time')].pivot(index='id',columns='model',values='rank')
meth=['Z_risk_mean','IF_signed','Huber_weak']
top=r[meth].le(20)
b=matrix().loc[r.index]
eligible=~b.symbol.isin(pd.read_csv(P/'corrections_all.csv').symbol)&~b.symbol.isin(pd.read_csv(R/'verification_selection.csv').symbol)
rng=np.random.default_rng(42)
selection=[]
for k,h in [('shared',top.sum(axis=1)>=2)]+[(k,top[k]&top.sum(axis=1).eq(1)) for k in meth]+[('control',r[meth].min(axis=1)>260)]:
 a=r[h&eligible].copy()
 a['pick']=rng.random(len(a)) if k=='control' else a[meth].min(axis=1)
 for i in a.sort_values('pick').index[:3]:
  selection.append((i,k));eligible&=b.symbol.ne(b.at[i,'symbol'])
sel=pd.DataFrame(selection,columns=['id','stratum']).drop_duplicates('id')
save(sel,'case_key')
masked=b.loc[sel.id,['id','industry','status','review_scope','pages','declared_unit_bs','declared_unit_pl','declared_unit_cf']+inputs+F].sample(frac=1,random_state=42)
save(masked,'masked_cases')
print(masked[['id','pages','declared_unit_bs']+inputs].round(3).to_string(index=False))
