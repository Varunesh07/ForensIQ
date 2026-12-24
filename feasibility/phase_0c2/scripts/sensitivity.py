from models import *
from analyze import load
from threadpoolctl import threadpool_limits
def main():
 x,m=datasets()
 folded=load('evaluation_splits')
 results=[];scores=[];changes=[];pca=[];seedcheck=[]
 for design in ['time','firm']:
  pool=simulate(x[x[design]=='test'],'test')
  for n in ['F1','F2','F3','F4','F5','F6']:
   fs=sets[n]
   ids=folded[folded.config==n]
   train=x[(x[design]=='train')&x.id.isin(ids.id)]
   allow=['real']+scenarios[:6]+({'F3':['liquidity'],'F5':['inventory','receivables']}.get(n,[]))
   z=pool[pool.id.isin(ids.id)&pool.scenario.isin(allow)].reset_index(drop=True)
   screens=ids[ids.screened].id
   real=z.scenario=='real'
   z0=z[real]
   group=z[~real].groupby(['scenario','level','trial'])
   for model in ['IF_signed','PCA_log','Zmax','IF_log']:
    for variant in (['extended','base'] if n!='F1' else ['extended']):
     features=fs if variant=='extended' else core
     def fit(t,v):
      if model=='Zmax':return statistical(t,v,features,model)[0],None
      y,_,_,_,est=ml(t,v,features,model)
      return y,est
     y,est=fit(train,z)
     if model=='PCA_log':
      pca.append(dict(design=design,config=n,variant=variant,components=3,features=len(features),explained=est.explained_variance_ratio_.sum()))
     if n=='F1' and model=='IF_log':
      check=transform(train,z0,features,'log')
      for mode in ['standard','robust','log','winsor','percentile','signed','peer']:
       ta=transform(train,train,features,mode);tb=transform(train,z0,features,mode)
       pair=[-IsolationForest(n_estimators=128,max_samples=128,random_state=k).fit(ta).score_samples(tb) for k in [seed,73]]
       seedcheck.append(dict(design=design,mode=mode,spearman=pd.Series(pair[0]).corr(pd.Series(pair[1]),method='spearman'),shared20=len(set(np.argsort(pair[0])[-20:])&set(np.argsort(pair[1])[-20:]))))
     yscreen=None
     if variant=='extended' and design=='time' and model in ['IF_signed','Zmax']:
      yscreen,_=fit(train[train.id.isin(screens)],z)
     for (kind,level,trial),v in group:
      ix=v.index;control=z0.index
      def ap(score,i,j):
       from sklearn.metrics import average_precision_score
       return average_precision_score(np.r_[np.zeros(len(i)),np.ones(len(j))],np.r_[score[i],score[j]])
      results.append(dict(design=design,config=n,variant=variant,model=model,scenario=kind,level=level,trial=trial,positives=len(ix),controls=len(control),ap=ap(y,control,ix)))
      if yscreen is not None:
       i=z0[z0.id.isin(screens)].index;j=v[v.id.isin(screens)].index
       if len(j):changes.append(dict(config=n,model=model,scenario=kind,level=level,trial=trial,full_train=ap(y,i,j),screen_train=ap(yscreen,i,j),common_test=len(i)))
     if variant=='extended' and model=='IF_signed':
      scores.append(z0[['id','symbol','industry']].assign(config=n,design=design,score=y[real],rank=rankdata(-y[real],method='ordinal')))
 r=pd.DataFrame(results)
 save(r,'sensitivity_trials')
 r['scope']=np.where(r.scenario.isin(scenarios[:6]),'original_six','additional')
 r=pd.concat([r,r.assign(scope='all')])
 table=r.groupby(['design','config','model','scope','variant']).ap.mean().unstack().reset_index()
 table['delta']=table.extended-table.base
 save(table,'scenario_scope')
 save(changes,'matched_screening')
 save(pd.concat(scores),'extended_signed_rankings')
 save(pca,'pca_variance');save(seedcheck,'seed_stability')
 # quantify input overlap and verify deterministic expressions on observed support
 relations={'ROA':x.net_margin*x.asset_turnover,'accruals':x.ROA-x.ocf_margin*x.asset_turnover,'fcf_margin':x.ocf_margin-x.capex_sales,'tr_gap':x.receivables_growth-x.sales_growth,'stock_gap':x.inventory_growth-x.sales_growth,'ocf_assets':x.ocf_margin*x.asset_turnover*(1+1/(1+x.asset_growth))/2,'cash_conversion':x.ocf_margin/x.net_margin.where(x.net_margin>0)}
 checks=[]
 for k,v in relations.items():
  err=(v-x[k]).abs().dropna()
  assert err.max()<1e-8
  checks.append(dict(target=k,n=len(err),max_absolute_error=err.max()))
 save(checks,'exact_dependencies')
 save(pd.DataFrame([dict(feature=k,min=x[k].min(),median=x[k].median(),max=x[k].max(),missing=x[k].isna().sum()) for k in read(C/'dictionary.csv').feature]),'extremes')
if __name__=='__main__':
 with threadpool_limits(limits=1):main()

