from models import *
from sklearn.metrics import mean_absolute_error,mean_squared_error,r2_score
from threadpoolctl import threadpool_limits
from scipy.stats import spearmanr
import warnings
trials=[];summary=[];rankings=[];resids=[];refs=[];decisions=[];effects=[];rawscores=[]
x,m=datasets()
flags=read(O/'evaluation_splits.csv')
baseMethods=['Zmax','Tail','IF_log']
search=['IF_standard','IF_robust','IF_winsor','IF_peer','IF73_log','LOF15_log','LOF35_log','SVM1_log','SVM2_log','SVM3_log','SVM1_standard','PCA_log']
cash=['Median_cash','OLS_cash','Ridge_cash','Huber_cash','RidgePlus_cash']
def suite(n,design):
 if n=='F1':
  return stats+['Random','IF_log','IF_signed','IF_percentile']+search+cash+['Huber_assets','Median_assets','Ridge_assets']
 if n=='F0':return baseMethods+['Zmean','MAD','Huber_cash','IF_signed']
 if n=='F2':return baseMethods+['Peer','IF_peer','PCA_log','LOF15_log']
 if n=='F5':return baseMethods+['Huber_receivables','Huber_inventory','Median_receivables','Median_inventory']
 return baseMethods
def groups(z):
 return [(k,g.index.values) for k,g in z[z.scenario!='real'].groupby(['scenario','level','trial'])]
def evaluate(tr,z,fs,name,key,valid=None):
 start=time.perf_counter()
 n=(z.scenario=='real').sum()
 real=z.iloc[:n]
 family='stat' if name in stats else 'random' if name=='Random' else 'reg' if name.split('_')[-1] in targets else 'ml'
 info=dict(**key,model=name,family=family)
 detail=key['part']=='test' and key['config']=='F1' and key['design']=='time'
 if family=='stat':
  score,dev,ref,sd=statistical(tr,z,fs,name)
  if detail:
   for j,k in enumerate(fs):
    refs.append(pd.DataFrame(dict(id=real.id,model=name,feature=k,value=real[k],deviation=dev[:n,j],reference=ref[:n,j],scale=sd[:n,j],q10=tr[k].quantile(.1),q90=tr[k].quantile(.9),direction=np.where(dev[:n,j]>0,'high',np.where(dev[:n,j]<0,'low','central')))))
 elif family=='random':score=np.random.default_rng(seed).random(len(z))
 elif family=='reg':
  score,pred,e,target,predictors=regression(tr,z,name)
  err=e[:n]
  resids.append(dict(**info,target=target,predictors=' '.join(predictors),mae=abs(err).mean(),rmse=np.sqrt((err**2).mean()),r2=r2_score(real[target],pred[:n]),p05=np.quantile(err,.05),median=np.median(err),p95=np.quantile(err,.95)))
 else:
  score,fn,trans,med,est=ml(tr,z,fs,name)
  if detail and name in ['IF_log','IF_signed','IF_peer','PCA_log','LOF15_log','LOF35_log','SVM1_log','SVM2_log','SVM3_log','SVM1_standard']:
   for j,k in enumerate(fs):
    a=trans[:n].copy()
    if name=='PCA_log':delta=(a-est.inverse_transform(est.transform(a)))[:,j]**2
    else:
     a[:,j]=med[j];delta=score[:n]-fn(a)
    effects.append(pd.DataFrame(dict(id=real.id,model=name,feature=k,impact=delta,value=real[k],median=tr[k].median())))
 elapsed=time.perf_counter()-start
 assert np.isfinite(score).all()
 g=groups(z)
 if valid is None:
  def objective(cut):
   fp=(score[:n]>=cut).sum()
   return np.mean([2*(score[ix]>=cut).sum()/(len(ix)+fp+(score[ix]>=cut).sum()) for _,ix in g])
  cut=max(np.quantile(score[:n],[.8,.9,.95,.975,.99]),key=objective)
 else:cut=valid
 out=[]
 for (kind,l,t),ix in g:
  met=metrics(np.r_[score[:n],score[ix]],n,cut)
  out.append(dict(**info,scenario=kind,level=l,trial=t,positive=len(ix),controls=n,**met))
 trials.extend(out)
 avg={k:np.mean([u[k] for u in out]) for k in met}
 summary.append(dict(**info,cut=cut,flagged=(score[:n]>=cut).sum(),seconds=elapsed,n=n,**avg))
 if key['part']=='test':
  ranks=pd.DataFrame(dict(**info,id=real.id,symbol=real.symbol,industry=real.industry,year=real[Y],score=score[:n],rank=rankdata(-score[:n],method='ordinal'),peer_complete=real.peer_complete))
  if family=='reg':
   ranks['actual']=real[target];ranks['expected']=pred[:n];ranks['residual']=err
  rankings.append(ranks)
  if key['config']=='F1' and name in ['IF_log','IF_peer','IF_signed','Zmax','Tail','Zmean','MAD','Huber_cash','RidgePlus_cash','LOF15_log','LOF35_log','PCA_log','SVM1_log','SVM2_log','SVM3_log','SVM1_standard']:
   rawscores.append(z[['id','symbol','scenario','level','trial']].assign(model=name,design=key['design'],score=score))
 return cut,avg['ap']
def run(design):
 old=x.copy()
 for k in core+[P]:old[k]=m[k]
 pools={}
 for original,frame in [(False,x),(True,old)]:
  pools[original]={phase:simulate(frame[frame[design]==phase],phase) for phase in ['valid','test']}
 if design=='time':
  z=pools[True]['test']
  inp=read(B/'synthetic_inputs.csv')
  print('Archived inputs',len(inp),flush=True)
  raw=[S,P,A,CFO,'prev_sales','prev_assets']
  q=z[z.scenario.isin(scenarios[:6])]
  if len(inp)==len(q):
   assert q.id.tolist()==inp.id.tolist()
   np.testing.assert_allclose(q[raw],inp[raw])
  z[z.scenario!='real'][['id','scenario','level','trial']+raw].to_csv(D/'original_interventions.csv',index=False)
 for n in sets:
  ids=flags[flags.config==n]
  for screened in ([False,True] if n in ['F2','F3','F4','F5'] and design=='time' else [False]):
   active=ids[ids.screened].id if screened else ids.id
   universe=old if n=='F0' else x
   tr=universe[universe.id.isin(active)&universe[design].eq('train')]
   allowed=['real']+scenarios[:6]+({'F3':['liquidity'],'F5':['receivables','inventory']}.get(n,[]))
   data={p:pool[pool.id.isin(active)&pool.scenario.isin(allowed)].reset_index(drop=True) for p,pool in pools[n=='F0'].items()}
   label=n+('_screen' if screened else '')
   plans=[(label,sets[n],baseMethods if screened else suite(n,design))]
   if label=='F2' and design=='time':
    for f in sets[n][5:]:
     plans.append(('omit_'+f,[k for k in sets[n] if k!=f],['Zmax','IF_log']))
   if n not in ['F0','F1']:
    plans.append((label+'_base',core,baseMethods+(['LOF15_log','PCA_log','Peer','IF_peer'] if label=='F2' else [])))
   for config,fs,methods in plans:
    print(design,config,len(tr),len(methods),flush=True)
    results={}
    for phase in ['valid','test']:
     z=data[phase].copy()
     z['peer_complete']=peer(tr,z,fs)[1]
     assert np.isfinite(z[fs]).all().all()
     if phase=='test' and n=='F1':
      for prefix in ['LOF','SVM']:
       best=max((k for k in methods if k.startswith(prefix)),key=lambda k:results[k][1])
       methods=[k for k in methods if not k.startswith(prefix) or k==best]
     for name in methods:
      key=dict(design=design,config=config,part=phase)
      if phase=='valid':results[name]=evaluate(tr,z,fs,name,key)
      else:evaluate(tr,z,fs,name,key,results[name][0])
    for k,(cut,ap) in results.items():decisions.append(dict(design=design,config=config,model=k,validation_ap=ap,retained=k in methods))
  save(summary,'model_comparison')
  save(trials,'synthetic_anomaly_results')
  save(pd.concat(rankings),'real_anomaly_rankings')
if __name__=='__main__':
 start=time.perf_counter()
 with threadpool_limits(limits=1):
  for design in ['time','firm']:run(design)
 save(resids,'regression_results')
 save(decisions,'validation_selection')
 save(pd.concat(refs),'statistical_deviations')
 save(pd.concat(effects),'perturbations')
 pd.concat(rawscores).to_csv(O/'paired_scores.csv.gz',index=False)
 print('seconds',time.perf_counter()-start)

