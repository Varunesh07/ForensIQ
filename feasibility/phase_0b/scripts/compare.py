from experiment import *
a=pd.read_csv(R/'synthetic_scores.csv')
methods=['Z_risk_mean','MAD_risk_mean','IF_signed','Huber_weak']
cut=pd.read_csv(R/'model_comparison.csv').query("panel=='B5' and design=='time' and part=='test'").set_index('model').cutoff
rng=np.random.default_rng(seed)
symbols,ix=np.unique(a.symbol,return_inverse=True)
arr=a[methods].values
gs=list(groups(a))
def ap(y,s):
 order=np.argsort(-s,kind='stable')
 c=y[order].cumsum()
 end=np.r_[np.flatnonzero(np.diff(s[order])),len(s)-1]
 return (np.diff(np.r_[0,c[end]])*c[end]/(end+1)).sum()/c[-1]
boot=[]
for trial in range(200):
 freq=rng.multinomial(len(symbols),np.ones(len(symbols))/len(symbols))[ix]
 row=[]
 for _,_,_,j,y in gs:
  ii=np.repeat(np.arange(len(j)),freq[j])
  if y[ii].sum():row.append([ap(y[ii],s) for s in arr[j[ii]].T])
 boot.append(np.mean(row,axis=0))
z=pd.DataFrame(boot,columns=methods)
for k in methods[1:]:z[k+'_minus_Z']=z[k]-z[methods[0]]
save(z.describe(percentiles=[.025,.975]).reset_index(),'bootstrap')
rows=[]
for k,l,r,j,y in gs:
 for budget in ['cut','20']:
  s=arr[j]
  hit=s>=cut[methods].values if budget=='cut' else np.argsort(np.argsort(-s,axis=0,kind='stable'),axis=0)<20
  for h,m in enumerate(methods[1:],1):
   for typ,mask in [('injected',y==1),('control',y==0)]:
    u,v=hit[mask,0],hit[mask,h]
    rows.append([k,l,r,budget,m,typ,len(u),u.sum(),v.sum(),(u&v).sum(),(~u&v).sum(),(u&~v).sum()])
save(pd.DataFrame(rows,columns='scenario level trial budget method type n Z hits both extra lost'.split()),'complementarity')
rows=[]
for p in R.glob('paired_[BC]*.csv'):
 panel=p.stem[7:]
 if panel=='B5':continue
 t=pd.read_csv(p)
 ref=a[a.id.isin(t.id)].reset_index(drop=True)
 if panel in ['B6','C6']:ref=pd.read_csv(R/('paired_'+panel[0]+'5_on_'+panel+'.csv'))
 assert (ref.iloc[:,:6].values==t.iloc[:,:6].values).all()
 for m in t.columns[6:]:
  for label,x in [('reference',ref),('variant',t)]:
   rows.append([panel,m,label,np.mean([ap(y,x[m].values[j]) for _,_,_,j,y in groups(t)])])
save(pd.DataFrame(rows,columns='panel method run ap'.split()),'paired_results')
save(pd.read_csv(R/'synthetic_anomaly_results.csv').query("panel=='B5' and design=='time' and part=='test'").groupby(['model','scenario','level']).mean(numeric_only=True).reset_index(),'by_scenario')

exclusive=[]
for k,l,r,j,y in gs:
 x=a.iloc[j]
 union=set().union(*(set(x.nlargest(20,h+'_risk_mean').index) for h in ['MAD','Z','IQR','Tail']))
 for method in ['IF_signed','Huber_weak']:
  new=x.nlargest(20,method).index.difference(union)
  exclusive.append([k,l,r,method,len(new),a.loc[new,'source'].eq('synthetic').sum()])
save(pd.DataFrame(exclusive,columns='scenario level trial method extra_reviews extra_injections'.split()),'incremental_top20')

