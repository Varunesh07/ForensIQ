from analyze import *
def review():
 h=load('persistent_ranking').sort_values('id')
 z=load('real_anomaly_rankings').query("design=='time' and config=='F1'")
 real=z.pivot(index='id',columns='model',values='score')
 x,_=datasets()
 d=h.merge(x[['id','industry','ocf_assets','total_assets','prev_assets','cfo','accruals']],on='id',validate='1:1')
 # common consecutive fiscal year pairs, no use of validation or training rows as injected records
 trials=[];bud=[]
 current=x.set_index('id').loc[d.id].reset_index()
 tr=x[x.time=='train']
 methods=['Zmax','Tail','IF_signed','RidgePlus_cash','current_cash','persistent_cash']
 for level,w in enumerate([.02,.06,.15]):
  for trial in range(3):
   rng=np.random.default_rng(seed+900+10*level+trial)
   ix=np.flatnonzero(rng.random(len(d))<.12)
   shift=w*rng.uniform(.85,1.15,len(ix))
   syn=current.iloc[ix].copy()
   syn[CFO]-=shift*syn[A]
   syn['ocf_assets']=syn[CFO]/syn[A]
   syn['accruals']=2*(syn[P]-syn[CFO])/(syn[A]+syn.prev_assets)
   for model in methods:
    if model=='current_cash':base=-d.ocf_assets.values;new=base[ix]+shift
    elif model=='persistent_cash':base=d.persistent_cash_score.values;new=base[ix]+shift
    else:
     base=real.loc[d.id,model].values
     if model=='IF_signed':new=ml(tr,syn,core,model)[0]
     elif model=='RidgePlus_cash':new=regression(tr,syn,model)[0]
     else:new=statistical(tr,syn,core,model)[0]
    scores=np.r_[base,new]
    results=metrics(scores,len(d),0.)
    trials.append(dict(level=level,trial=trial,model=model,positive=len(ix),n=len(d),**{k:v for k,v in results.items() if k!='f1'}))
    if level==0 and trial==0:
     for label,k in budgets(len(d)).items():
      top=d.iloc[np.argsort(-base,kind='stable')[:k]]
      bud.append(dict(model=model,budget=label,real_volume=k,repeat_slots=k-top.symbol.nunique(),largest_industry_share=top.industry.value_counts(normalize=True).max()))
 save(trials,'persistence_comparison');save(bud,'persistence_budgets')
 # Addition of a distinct ML queue after a fixed statistical ranking
 scores=read(O/'paired_scores.csv.gz')
 added=[]
 for design,r in scores.groupby('design'):
  a=r.pivot(index=['id','scenario','level','trial'],columns='model',values='score').reset_index()
  for (kind,l,t),b in a[a.scenario!='real'].groupby(['scenario','level','trial']):
   allrows=pd.concat([a[a.scenario=='real'],b]).sample(frac=1,random_state=seed+10*l+t)
   hits=set(b.index)
   for first,second in [('Tail','IF_signed'),('Tail','RidgePlus_cash'),('Zmax','IF_signed'),('Zmax','Tail')]:
    primary=allrows.nlargest(15,first)
    extra=allrows.drop(primary.index).nlargest(5,second)
    single=allrows.nlargest(20,first)
    added.append(dict(design=design,scenario=kind,level=l,trial=t,primary=first,secondary=second,
     combined_recall=len((set(primary.index)|set(extra.index))&hits)/len(hits),single_recall=len(set(single.index)&hits)/len(hits)))
 save(added,'fixed_capacity')
 # Per-observation reference details on each extended panel
 refs=[]
 for n in sets:
  frame=read(D/(n+'.csv'))
  tr=frame[frame.time=='train'];test=frame[frame.time=='test']
  for k in (['Zmax','Tail','Peer'] if n in ['F1','F2'] else ['Zmax','Tail']):
   score,dev,loc,sd=statistical(tr,test,sets[n],k)
   for j,f in enumerate(sets[n]):
    refs.append(pd.DataFrame(dict(config=n,id=test.id,model=k,feature=f,value=test[f],reference=loc[:,j],scale=sd[:,j],deviation=dev[:,j],screen_direction='low' if f in negative else 'high',score=score,rank=rankdata(-score,method='ordinal'))))
 save(pd.concat(refs),'panel_explanations')
if __name__=='__main__':review()

