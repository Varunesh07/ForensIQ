from data import *
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import LocalOutlierFactor
from sklearn.decomposition import PCA
from sklearn.svm import OneClassSVM
from sklearn.linear_model import Ridge,HuberRegressor,LinearRegression
from scipy.stats import rankdata
S,P,A,CFO='revenue_from_operations profit_for_year total_assets cfo'.split()
scenarios='profit cash expansion accrual joint prior_sales receivables inventory liquidity'.split()
def simulate(x,phase):
 blocks=[x.assign(scenario='real',level=-1,trial=-1)]
 for j,k in enumerate(scenarios):
  for level in range(3):
   for trial in range(3):
    rng=np.random.default_rng(seed+(1000 if phase=='valid' else 2000)+100*j+level*10+trial)
    keep=rng.random(len(x))<.12
    if not keep.any():keep[0]=True
    a=x[keep].copy()
    w=np.array([.02,.06,.15])[level]*rng.uniform(.85,1.15,len(a))
    amt=w*a[A]
    if k=='profit':a[P]+=amt
    if k=='cash':a[CFO]-=amt
    if k=='expansion':a[A]*=1+3*w
    if k=='accrual':
     a[P]+=.65*amt;a[CFO]-=.65*amt
    if k=='joint':
     a[S]*=1+w;a[A]*=1+1.5*w;a[P]+=.45*amt;a[CFO]-=.5*amt
    if k=='prior_sales':a.prev_sales/=1+4*w
    if k=='receivables':a.trade_receivables+=amt
    if k=='inventory':a.inventories+=amt
    if k=='liquidity':a.total_current_liabilities+=amt
    blocks.append(a.assign(scenario=k,level=level,trial=trial))
 z=pd.concat(blocks,ignore_index=True)
 # Only computed modelling fields leave this function. Other extended ratios are excluded.
 avg=(z[A]+z.prev_assets)/2
 z['sales_growth']=z[S]/z.prev_sales-1
 z['asset_growth']=z[A]/z.prev_assets-1
 z['net_margin']=z[P]/z[S]
 z['ocf_assets']=z[CFO]/z[A]
 z['accruals']=(z[P]-z[CFO])/avg
 z['asset_turnover']=z[S]/avg
 z['finance_cost_sales']=z.finance_costs/z[S]
 z['ROA']=z[P]/avg
 z['ocf_margin']=z[CFO]/z[S]
 z['equity_assets']=z.total_equity/z[A]
 for name,f,gap in [('receivables_growth','trade_receivables','tr_gap'),('inventory_growth','inventories','stock_gap')]:
  z[name]=z[f]/z['prev_'+f].where(z['prev_'+f]>0)-1
  z[gap]=z[name]-z.sales_growth
 z['current_ratio']=z.total_current_assets/z.total_current_liabilities.where(z.total_current_liabilities>0)
 return z
def scale(v):
 q,m,h=np.percentile(v,[25,50,75],axis=0)
 return m,np.where(h>q,h-q,1)
def signed(x):return np.sign(x)*np.log1p(abs(x)/.1)
def peer(tr,z,fs):
 m,d=scale(tr[fs].values)
 loc=np.tile(m,(len(z),1)); spread=np.tile(d,(len(z),1))
 used=np.zeros(len(z),bool)
 for g,r in tr.groupby('industry'):
  ix=z.industry.eq(g).values
  if len(r)>=25 and r.symbol.nunique()>=8:
   v,w=scale(r[fs].values)
   good=r[fs].quantile(.75).values>r[fs].quantile(.25).values
   loc[ix]=np.where(good,v,m);spread[ix]=np.where(good,w,d);used[ix]=good.all()
 return (z[fs].values-loc)/spread,used,loc,spread
def transform(tr,z,fs,mode):
 a=tr[fs].values;b=z[fs].values
 if mode=='percentile':
  return np.column_stack([(np.searchsorted(np.sort(u),v,'left')+np.searchsorted(np.sort(u),v,'right')+1)/(2*(len(a)+1)) for u,v in zip(a.T,b.T)])
 if mode in ('signed','original'):
  lo,m,hi=np.quantile(a,[.25,.5,.75],axis=0)
  h=1.4826*np.median(abs(a-m),axis=0)
  d=np.where(h>1e-10,h,np.where(hi>lo,(hi-lo)/1.349,1))
  t=np.arcsinh(a/d);u=np.arcsinh(b/d)
  return u if mode=='signed' else (u-t.mean(0))/np.where(t.std(0)>0,t.std(0),1)
 if mode=='peer':return peer(tr,z,fs)[0]
 if mode=='standard':return (b-a.mean(0))/np.where(a.std(0)>0,a.std(0),1)
 if mode=='winsor':
  lo,hi=np.percentile(a,[1,99],axis=0)
  a=np.clip(a,lo,hi);b=np.clip(b,lo,hi)
 if mode=='log':a,b=signed(a),signed(b)
 m,d=scale(a)
 return (b-m)/d
negative={'ocf_assets','asset_turnover','current_ratio','equity_assets','ocf_margin'}
def statistical(tr,z,fs,name):
 a,b=tr[fs].values,z[fs].values
 m,d=scale(a)
 lo,hi=np.percentile(a,[25,75],axis=0)
 ref=np.broadcast_to(m,b.shape);sd=np.broadcast_to(d,b.shape)
 if name.startswith('Z'):
  ref=np.broadcast_to(a.mean(0),b.shape)
  sd=np.broadcast_to(np.where(a.std(0,ddof=1)>0,a.std(0,ddof=1),1),b.shape)
  dev=(b-ref)/sd
 elif name=='MAD':
  h=1.4826*np.median(abs(a-m),axis=0)
  sd=np.broadcast_to(np.where(h>0,h,d/1.349),b.shape)
  dev=(b-m)/sd
 elif name=='IQR':dev=(b-np.clip(b,lo,hi))/d
 elif name=='Peer':dev,_,ref,sd=peer(tr,z,fs)
 elif name=='Tail':
  dev=np.column_stack([(np.searchsorted(np.sort(u),v,'left')+np.searchsorted(np.sort(u),v,'right')+1)/(len(a)+1)-1 for u,v in zip(a.T,b.T)])
 else:raise ValueError(name)
 risk=abs(dev) if name=='Ztwo' else np.maximum(0,dev*np.array([-1 if k in negative else 1 for k in fs]))
 return (risk.mean(1) if name in ['Zmean','MAD','Peer','IQR'] else risk.max(1)),dev,ref,sd
stats=['Zmean','Zmax','MAD','Tail','Ztwo','IQR','Peer']
targets={'cash':('ocf_assets',['sales_growth','asset_growth','net_margin']),'assets':('asset_growth',['sales_growth']),'receivables':('receivables_growth',['sales_growth']),'inventory':('inventory_growth',['sales_growth'])}
def regression(tr,z,name):
 algo,task=name.split('_')
 target,fs=targets[task]
 if task=='cash' and algo=='RidgePlus':fs=fs+['asset_turnover']
 y=tr[target].values
 if algo=='Median':pred=np.repeat(np.median(y),len(z))
 else:
  model={'OLS':LinearRegression(),'Ridge':Ridge(5),'RidgePlus':Ridge(5),'Huber':HuberRegressor(max_iter=500)}[algo]
  mode='original' if algo=='Huber' and task=='cash' else 'log'
  pred=model.fit(transform(tr,tr,fs,mode),y).predict(transform(tr,z,fs,mode))
 e=z[target].values-pred
 return (-e if task=='cash' else e),pred,e,target,fs
def ml(tr,z,fs,name):
 model,mode=name.split('_')
 a,b=[transform(tr,v,fs,mode) for v in [tr,z]]
 if model.startswith('IF'):est=IsolationForest(n_estimators=128,max_samples=min(128,len(a)),random_state=seed if model=='IF' else 73)
 if model.startswith('LOF'):est=LocalOutlierFactor(n_neighbors=int(model[3:]),novelty=True)
 if model.startswith('SVM'):
  nu,gamma={'SVM1':(.05,'scale'),'SVM2':(.1,.1),'SVM3':(.05,.5)}[model]
  est=OneClassSVM(nu=nu,gamma=gamma)
 if model=='PCA':est=PCA(n_components=3,svd_solver='full')
 est.fit(a)
 def score(u):
  if model=='PCA':return ((u-est.inverse_transform(est.transform(u)))**2).sum(1)
  return -est.score_samples(u)
 return score(b),score,b,np.median(a,axis=0),est
def metrics(scores,n,cut):
 # First n unchanged, remaining rows injected. Tie-aware AP and AUC.
 y=np.arange(len(scores))>=n
 order=np.argsort(-scores,kind='stable')
 v=scores[order];p=y[order].cumsum()
 end=np.r_[v[:-1]!=v[1:],True]
 tp=p[end];k=np.arange(1,len(y)+1)[end];pos=len(y)-n
 ap=(np.diff(np.r_[0,tp])*tp/k).sum()/pos
 auc=np.trapezoid(np.r_[0,tp/pos],np.r_[0,(k-tp)/n])
 hit=scores>=cut
 r=dict(ap=ap,auc=auc,f1=2*hit[n:].sum()/(hit.sum()+pos))
 for label,h in budgets(len(y)).items():
  # fractional credit at tied boundary
  high=v>v[h-1];equal=v==v[h-1]
  correct=y[order][high].sum()+(h-high.sum())*y[order][equal].mean()
  r['p'+label]=correct/h;r['r'+label]=correct/pos
 return r
def budgets(n):return {str(i):min(i,n) for i in [5,10,20,50]}|{'05pct':int(np.ceil(.05*n)),'10pct':int(np.ceil(.1*n))}

