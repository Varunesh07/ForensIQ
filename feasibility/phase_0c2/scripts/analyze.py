from models import *
from itertools import combinations
def load(n):return read(O/(n+'.csv'))
def compare():
 allm=load('model_comparison')
 u=allm[allm.part=='test'].copy()
 rank=load('real_anomaly_rankings')
 t=load('synthetic_anomaly_results').query("part=='test'")
 for n,f in [('statistical','stat'),('multivariate','ml')]:save(allm[allm.family==f],n+'_model_results')
 save(allm[(allm.config=='F1')&allm.model.str.startswith('IF')],'preprocessing_comparison')
 save(t.groupby(['design','config','model','scenario','level'])[['ap','auc','p20','r20','f1']].mean().reset_index(),'anomaly_type_performance')
 matched=[];stability=[]
 for (design,n),g in u.groupby(['design','config']):
  if n.endswith('_base'):continue
  baseline={'F1':'F0','F6':'F2'}.get(n,'F2' if n.startswith('omit') else n+'_base')
  for ref in dict.fromkeys([baseline,n+'_base']):
   if n.endswith('_screen'):ref=n[:-7] if ref==baseline else ref
   for k in g.model:
    test=u[(u.config==ref)&(u.design==design)&(u.model==k)]
    if test.empty:continue
    r=g[g.model==k].iloc[0];b=test.iloc[0]
    z=rank[(rank.design==design)&(rank.model==k)]
    a=z[z.config==n].set_index('id').score;v=z[z.config==ref].set_index('id').score
    paired=a.index.equals(v.index)
    if paired:
     matched.append(dict(design=design,config=n,reference=ref,model=k,n=len(a),ap=r.ap,control_ap=b.ap,delta_ap=r.ap-b.ap,delta_auc=r.auc-b.auc))
    common=a.index.intersection(v.index)
    stability.append(agreement(a.loc[common],v.loc[common],design,n,ref,k,k))
 # screened vs full on common keys and matched screened control
 for n in ['F2','F3','F4','F5']:
  for k in ['IF_log','Zmax','Tail']:
   sel=u[(u.design=='time')&(u.model==k)].set_index('config')
   a=sel.loc[n+'_screen'];b=sel.loc[n+'_screen_base']
   matched.append(dict(design='time',config=n+'_screen',reference=n+'_screen_base',model=k,n=a.n,ap=a.ap,control_ap=b.ap,delta_ap=a.ap-b.ap,delta_auc=a.auc-b.auc))
 save(pd.DataFrame(matched).drop_duplicates(),'matched_panel_comparison')
 save(pd.DataFrame(matched).drop_duplicates().query("reference in ['F0','F2'] or model=='IF_log'"),'feature_ablation')
 agree=[];bud=[]
 for design in ['time','firm']:
  z=rank[(rank.design==design)&(rank.config=='F1')]
  pivot=z.pivot(index='id',columns='model',values='score')
  for i,j in combinations(pivot.columns,2):
   a=agreement(pivot[i],pivot[j],design,'F1','F1',i,j)
   agree.append(a)
   if i.startswith('IF') and j.startswith('IF'):stability.append(a)
  for model,g in z.groupby('model'):
   q=u[(u.design==design)&(u.config=='F1')&(u.model==model)].iloc[0]
   for label,k in budgets(len(g)).items():
    top=g.nsmallest(k,'rank')
    bud.append(dict(design=design,model=model,budget=label,real_volume=k,repeat_slots=k-top.symbol.nunique(),largest_industry_share=top.industry.value_counts(normalize=True).max(),industry_count=top.industry.nunique(),synthetic_precision=q['p'+label],synthetic_recall=q['r'+label]))
 save(agree,'model_agreement');save(stability,'ranking_stability');save(bud,'alert_budget_analysis')
 save(t[t.config=='F1'].groupby(['design','model','scenario'])[['r5','r10','r20','r50','r05pct','r10pct']].mean().reset_index(),'budget_by_type')
def agreement(a,b,design,n,ref,k,j):
 return dict(design=design,config=n,reference=ref,model=k,other=j,common=len(a),rho=a.corr(b,method='spearman'),**{'shared'+str(h):len(set(a.nlargest(h).index)&set(b.nlargest(h).index)) for h in (5,10,20,50)})
def bootstrap():
 # One common company draw across all interventions, both models and all rows of a firm.
 z=read(O/'paired_scores.csv.gz')
 out=[];incr=[]
 for design in ['time','firm']:
  p=z[z.design==design].pivot(index=['symbol','id','scenario','level','trial'],columns='model',values='score').reset_index()
  codes,companies=pd.factorize(p.symbol)
  weights=np.random.default_rng(seed).multinomial(len(companies),np.ones(len(companies))/len(companies),size=250)
  real=p.index[p.scenario=='real']
  draws=[]
  for (s,l,t),v in p[p.scenario!='real'].groupby(['scenario','level','trial']):
   ix=real.append(v.index);w=weights[:,codes[ix]]
   y=np.arange(len(ix))>=len(real)
   aps={}
   for model in ['Zmax','IF_signed','IF_peer','RidgePlus_cash','Tail']:
    scores=p.loc[ix,model].values
    order=np.argsort(-scores)
    edge=np.r_[scores[order][:-1]!=scores[order][1:],True]
    tp=np.cumsum(w[:,order]*y[order],axis=1)[:,edge]
    total=np.cumsum(w[:,order],axis=1)[:,edge]
    aps[model]=(np.diff(tp,axis=1,prepend=0)*tp/np.maximum(total,1)).sum(1)/np.maximum(tp[:,-1],1)
   draws.append(pd.DataFrame(aps))
   top={k:set(np.argsort(-p.loc[ix,k].values,kind='stable')[:20]) for k in ['IF_signed','IF_peer','Zmax','Tail','RidgePlus_cash']}
   for k in ['IF_signed','IF_peer','RidgePlus_cash']:
    new=top[k]-top['Zmax']-top['Tail']
    incr.append(dict(design=design,scenario=s,level=l,trial=t,model=k,unique_hits=sum(i>=len(real) for i in new),unique_slots=len(new),stat_hits=sum(i>=len(real) for i in top['Zmax']),model_hits=sum(i>=len(real) for i in top[k])))
  means=sum(draws)/len(draws)
  for name in means.columns.drop('Zmax'):
   diff=means[name]-means.Zmax
   out.append(dict(design=design,model=name,reference='Zmax',draws=len(diff),low=diff.quantile(.025),median=diff.median(),high=diff.quantile(.975)))
 save(out,'cluster_intervals');save(incr,'incremental_hits')
def cases():
 x,m=datasets()
 z=load('real_anomaly_rankings').query("config=='F1' and design=='time'")
 rank=z.pivot(index='id',columns='model',values='rank')
 score=z.pivot(index='id',columns='model',values='score')
 hist=load('deterioration_analysis').set_index('id')
 raw=read(D/'B5_PAT_v1.csv').set_index('id')
 checks=read(C/'feature_checks.csv')
 danger=checks[checks.small_base|checks.pat_override|checks.scope_review].id
 used={};firms=set()
 def take(group,ids,count):
  for i in ids:
   if i in used or raw.loc[i,'symbol'] in firms:continue
   used[i]=group;firms.add(raw.loc[i,'symbol']);count-=1
   if not count:return
 take('agreement',rank[(rank.Zmax<=20)&(rank.IF_signed<=20)].sort_values('Zmax').index,2)
 take('ML-specific',rank[(rank.Zmax>20)&(rank.Tail>20)&(rank.IF_signed<=20)].sort_values('IF_signed').index,3)
 take('statistical',rank[rank.IF_signed>20].sort_values('Zmax').index,2)
 take('cash residual',rank[(rank.Zmax>20)&(rank.IF_signed>20)].sort_values('RidgePlus_cash').index,3)
 take('persistent weak cash',hist.loc[rank.index].dropna(subset=['persistent_cash_score']).sort_values('persistent_cash_score',ascending=False).index,3)
 take('quality review',rank[rank.index.isin(danger)].sort_values('Zmax').index,3)
 take('lower comparison',rank[(rank[['Zmax','IF_signed','RidgePlus_cash']]>260).all(axis=1)].sample(frac=1,random_state=seed).index,2)
 keep=['Zmax','Tail','IF_signed','PCA_log','RidgePlus_cash']
 cases=pd.DataFrame({'reason':pd.Series(used)}).join(raw).join(score[keep].add_prefix('score_')).join(rank[keep].add_prefix('rank_')).join(hist.drop(columns='symbol'))
 cases['status_0c3']='Awaiting independent financial investigation'
 cases['provenance']='phase_0b/B5_PAT_v1.csv + phase_0c1/results/feature_checks.csv via id'
 cases['quality_review']=cases.index.isin(danger)
 cases['small_base_features']=checks[checks.small_base].groupby('id').feature.agg('|'.join)
 cases.rename_axis('id').reset_index().to_csv(O/'phase_0c3_candidate_cases.csv',index=False)
 refs=load('statistical_deviations')
 eff=load('perturbations')
 examples=[]
 meaning=dict(sales_growth='Check sales perimeter and base',net_margin='Reconcile annual profit and operating revenue',asset_growth='Check investment or consolidation changes',ocf_assets='Review cash timing relative to closing assets',accruals='Reconcile profit and cash with working capital')
 for i,g in used.items():
  a=refs[(refs.id==i)&(refs.model=='Zmax')].copy()
  a['interpretation']=a.feature.map(meaning)
  r=z[(z.id==i)&(z.model=='RidgePlus_cash')].iloc[0]
  examples.append(dict(id=i,selection=g,stat=a.to_dict('records'),regression=dict(actual=r.actual,expected=r.expected,residual=r.residual,predictors=raw.loc[i,['sales_growth','asset_growth','net_margin']].to_dict()|{'asset_turnover':float(x.loc[x.id==i,'asset_turnover'].iloc[0])},interpretation='Cash yield below fitted relationship' if r.residual<0 else 'At or above fitted cash yield'),ML=eff[(eff.id==i)&eff.model.isin(['IF_signed','PCA_log'])].to_dict('records'),warning='Associations only. Confirm input quality and financial scope first.'))
 (O/'example_explanations.json').write_text(json.dumps(examples,indent=2,allow_nan=False))
 print(len(cases),'candidates')
if __name__=='__main__':
 compare();cases();bootstrap()

