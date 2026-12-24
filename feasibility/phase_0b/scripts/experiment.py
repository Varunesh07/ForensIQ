from models import *
from scipy.stats import spearmanr
from sklearn.metrics import r2_score
import itertools
# Ties for AP and AUC use grouped thresholds. K metrics give fractional credit at the boundary.
def metrics(y,s,t):
 n=len(y);p=y.sum()
 order=np.argsort(-s,kind='stable');a=s[order];u=y[order]
 end=np.r_[np.flatnonzero(np.diff(a)),n-1];cum=u.cumsum()[end];fp=end+1-cum
 ap=np.dot(np.diff(np.r_[0,cum]),cum/(end+1))/p
 auc=np.trapezoid(np.r_[0,cum/p],np.r_[0,fp/(n-p)])
 flag=s>=t;tp=y[flag].sum()
 res=dict(ap=ap,auc=auc,precision=tp/max(flag.sum(),1),recall=tp/p,f1=2*tp/(flag.sum()+p),flag_rate=flag.mean())
 for k in [10,20]:
  k=min(k,n);c=a[k-1];h=s>c;j=s==c;hit=y[h].sum()+(k-h.sum())*y[j].mean()
  res['p'+str(k)]=hit/k;res['r'+str(k)]=hit/p
 return res
def groups(a):
 neg=np.flatnonzero(a.source.eq('real'))
 for (k,l,r),ix in a.groupby(['scenario','size','trial']).indices.items():
  if l<0 or not len(ix):continue
  yield k,l,r,np.r_[neg,ix],np.r_[np.zeros(len(neg)),np.ones(len(ix))]
def performance(a,score,threshold):
 return [dict(scenario=k,level=l,trial=r,positives=int(y.sum()),controls=int(len(y)-y.sum()),**metrics(y,score[ix],threshold)) for k,l,r,ix,y in groups(a)]
def fit_eval(t,x,full,fs):
 out,at=forest(t,x,fs,full)
 pred={};raw={};ctx={}
 if len(fs)==5:
  st,raw,ctx=stat(t,x)
  out.update(st if full else {k:st[k] for k in ['MAD_two_max','MAD_risk_mean','peer_two_max','Z_two_max','Z_risk_mean']})
  pred=reg(t,x)
  for name,p in pred.items():
   if full or name=='Huber':
    out[name+'_weak']=p-x.ocf_assets.values
    out[name+'_abs']=abs(out[name+'_weak'])
 return out,pred,raw,at,ctx
def fit_threshold(x,s):
 base=s[x.source.eq('real')]
 options=[]
 for q in [.80,.90,.95,.975,.99]:
  t=np.quantile(base,q)
  vals=[]
  for _,_,_,ix,y in groups(x):
   pos=s[ix]>=t
   vals.append(2*y[pos].sum()/(pos.sum()+y.sum()))
  options.append((np.mean(vals),q,t))
 return max(options)
def stability(s,z):
 common=s.index.intersection(z.index);a=s.loc[common];b=z.loc[common]
 return dict(n=len(a),rho=a.corr(b,method='spearman'),top10=len(set(a.nlargest(10).index)&set(b.nlargest(10).index)),top20=len(set(a.nlargest(20).index)&set(b.nlargest(20).index)),max_shift=(a-b).abs().max())
def predict_experiment():
 b=matrix()
 splitrows=[];scores={};sim=[];rr=[];statout=[];attr=[];rank=[];cal=[];st=[];real_pred=[];synthpred={};explain=[]
 for design in ['time','firm']:
  parts=splits(b,design=='firm')
  valid=simulation(b[parts=='valid'],1000)
  test=simulation(b[parts=='test'],2000)
  # Training sets never see either evaluation pool. Sensitivities use common draws.
  for name in (['B5','C5','B5_clean','C5_clean','B6','C6','B6_clean','C6_clean','B5_on_B6','C5_on_C6'] if design=='time' else ['B5']):
   mask=pd.Series(True,index=b.index)
   if name.startswith('C'):mask&=~b.later
   if '6' in name:mask&=b.current_ratio.notna()
   if 'C6' in name:mask&=b.C6
   if name.endswith('clean'):mask&=~b.review_scope
   full=name=='B5';fs=Q if name[:2] in ['B6','C6'] else F
   t=b[mask&(parts=='train')];ids=set(b.index[mask])
   for i,p in zip(b.index,parts):splitrows.append([design,name,i,p if i in ids else 'excluded',b.at[i,'symbol'],b.at[i,Y]])
   va=valid[valid.id.isin(ids)].reset_index(drop=True);te=test[test.id.isin(ids)].reset_index(drop=True)
   x=pd.concat([va,te],ignore_index=True)
   print(design,name,len(t),len(va),len(te),flush=True)
   out,pred,raw,at,ctx=fit_eval(t,x,full,fs)
   real=x.source.eq('real').values;is_test=np.arange(len(x))>=len(va)
   ts=real&is_test;row=x[ts]
   for method,s in out.items():
    vf,q,cut=fit_threshold(va,s[:len(va)])
    for part,a,val in [('valid',va,s[:len(va)]),('test',te,s[len(va):])]:
     res=performance(a,val,cut)
     for z in res:sim.append(dict(design=design,panel=name,model=method,part=part,**z))
     control=val[a.source.eq('real')]
     cal.append([design,name,method,part,cut,q,vf,len(control),(control>=cut).sum(),np.mean([e['ap'] for e in res]),np.mean([e['auc'] for e in res]),np.mean([e['f1'] for e in res])])
    scores[design,name,method]=pd.Series(s[ts],index=row.id)
    if full:
     r=pd.Series(s[ts],index=row.id).rank(method='first',ascending=False)
     for i,sc in zip(row.id,s[ts]):rank.append([design,method,i,sc,int(r[i]),r[i]<=10,r[i]<=20,sc>=cut])
     if design=='time':synthpred[method]=s[len(va):]
   if full:
    for k,mat in raw.items():
     for j,id0 in zip(np.flatnonzero(ts),row.id):
      statout.append([design,id0,k,*mat[j],ctx[k][2][j] if k in ctx else len(t),ctx[k][3][j] if k in ctx else True])
    for k,m in at.items():
     for id0,vec in zip(x.id[real],m):
      if id0 in set(row.id):attr.append([design,id0,k,*vec])
    for j in np.flatnonzero(ts):
     rec=dict(design=design,id=x.id[j])
     for g,(mm,ss,n,u) in ctx.items():
      rec[g+'_n']=n[j];rec[g+'_local']=u[j]
      rec.update({g+'_'+k:v for k,v in zip(F,mm[j])})
     for k in F:rec['median_'+k]=t[k].median()
     explain.append(rec)
   for model,pre in pred.items():
    for part,ix in [('valid',real&~is_test),('test',ts)]:
     y=x.ocf_assets.values[ix];a=pre[ix];res=y-a
     rho=spearmanr(abs(res),a).statistic if np.std(a)>1e-10 else np.nan
     rr.append([design,name,model,part,len(y),abs(res).mean(),np.sqrt(np.mean(res**2)),r2_score(y,a),np.std(res),*np.quantile(res,[.01,.05,.5,.95,.99]),rho])
     if full:
      for id0,v,p in zip(x.id[ix],y,a):real_pred.append([design,part,id0,model,v,p,v-p])
   if design=='time':save(te[['id','symbol','source','scenario','size','trial']].join(pd.DataFrame({k:v[len(va):] for k,v in out.items() if k in ['IF_raw','IF_signed','Z_risk_mean','Huber_weak']})),'paired_'+name)
   if full and design=='time':
    test_full=te
 for (design,name,k),s in scores.items():
  for comparison in (['B5'] if name!='B5' else []):
   if (design,comparison,k) in scores:st.append(dict(design=design,panel=name,model=k,reference=comparison+' '+k,**stability(s,scores[design,comparison,k])))
  if name in ['B6','C6']:
   ref=name[0]+'5_on_'+name
   st.append(dict(design=design,panel=name,model=k,reference=ref+' '+k,**stability(s,scores[design,ref,k])))
  if name=='B5' and k!='IF_raw':st.append(dict(design=design,panel=name,model=k,reference='B5 IF_raw',**stability(s,scores[design,name,'IF_raw'])))
 save(st,'ranking_stability')
 save(pd.DataFrame(splitrows,columns=['design','panel','id','partition','symbol',Y]),'evaluation_splits')
 save(pd.DataFrame(rr,columns='design panel model part n mae rmse r2 residual_sd p01 p05 median p95 p99 abs_resid_fitted_spearman'.split()),'regression_results')
 save(pd.DataFrame(real_pred,columns='design part id model observed expected residual'.split()),'residuals')
 save(pd.DataFrame(statout,columns=['design','id','method',*F,'support','local_or_global_default']),'statistical_deviations')
 save(pd.DataFrame(attr,columns=['design','id','model',*F]),'forest_perturbations')
 save(explain,'reference_context')
 ranking=pd.DataFrame(rank,columns='design model id score rank top10 top20 above_cut'.split()).merge(b.reset_index(drop=True)[['id','symbol',Y,'industry','status','later','review_scope','corrected']+F],on='id')
 save(ranking.sort_values(['design','model','rank']),'real_anomaly_rankings')
 save(ranking[ranking.top20].sort_values(['design','model','rank']),'top20')
 save(sim,'synthetic_anomaly_results')
 table=pd.DataFrame(cal,columns='design panel model part cutoff validation_quantile validation_f1 real_n flagged ap auc f1'.split())
 keep=['precision','recall','p10','r10','p20','r20']
 table=table.merge(pd.DataFrame(sim).groupby(['design','panel','model','part'])[keep].mean().reset_index())
 save(table,'model_comparison')
 save(table[table.model.str.startswith('IF_')],'isolation_forest_results')
 save(table[table.model.str.split('_').str[0].isin(raw.keys())],'statistical_model_results')
 save(table[table.model.str.contains('IF_drop|IF_raw|IF_signed')],'feature_ablation')
 save(test_full[['id','symbol','source','scenario','size','trial']+inputs+F].join(pd.DataFrame(synthpred)),'synthetic_scores')
 test_full.loc[test_full.source.eq('synthetic'),['id','symbol','source','scenario','size','trial']+inputs+F].to_csv(R/'synthetic_inputs.csv',index=False)
if __name__=='__main__':predict_experiment()

