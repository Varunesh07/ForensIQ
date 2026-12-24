from base import *
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import LinearRegression,HuberRegressor,Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import GroupShuffleSplit
from scipy.stats import spearmanr
seed=19027
def splits(b,grouped=False):
 if not grouped:return np.select([b[Y]<=2022,b[Y]==2023],['train','valid'],'test')
 def split(x,p):return next(GroupShuffleSplit(1,test_size=p,random_state=seed).split(x,groups=x.symbol))
 i,j=split(b,.25);_,v=split(b.iloc[i],.2)
 a=np.full(len(b),'train',dtype='<U5');a[j]='test';a[i[v]]='valid'
 return a
def ref(x):
 q,m,u=np.quantile(x,[.25,.5,.75],axis=0)
 return m,np.median(abs(x-m),axis=0)*1.4826,q,u
def scale(x):
 m,d,l,h=ref(x)
 return np.where(d>1e-10,d,np.where(h>l,(h-l)/1.349,1))
def local(tr,x,group):
 key='industry' if group=='peer' else 'symbol'
 r=tr[F].to_numpy()
 med,s=ref(r)[0],scale(r)
 mm=np.tile(med,(len(x),1));ss=np.tile(s,(len(x),1));counts=np.zeros(len(x),int);use=np.zeros(len(x),bool)
 lookup=tr.groupby(key).indices
 for item,j in x.groupby(key).indices.items():
  i=lookup.get(item,[])
  counts[j]=len(i)
  if len(i)<(25 if group=='peer' else 4):continue
  if group=='peer' and tr.iloc[i].symbol.nunique()<8:continue
  a=r[i];m,d,l,h=ref(a);d=np.where(d>1e-10,d,(h-l)/1.349)
  mm[j]=np.where(d>1e-10,m,med);ss[j]=np.where(d>1e-10,d,s);use[j]=True
 return mm,ss,counts,use
def stat(tr,x):
 t=tr[F].values;z=x[F].values;m,d,l,h=ref(t)
 sd=t.std(axis=0,ddof=1)
 pct=[]
 for a,c in zip(t.T,z.T):
  v=np.sort(a)
  pct.append((np.searchsorted(v,c)+np.searchsorted(v,c,'right')+1)/(2*(len(v)+1)))
 pct=np.array(pct).T
 raw=dict(Z=(z-t.mean(0))/np.where(sd>0,sd,1),MAD=(z-m)/scale(t),IQR=np.where(z>h,z-h,np.where(z<l,z-l,0))/np.where(h>l,h-l,scale(t)),Tail=2*pct-1)
 ctx={}
 for g in ['peer','history']:
  mm,ss,n,use=local(tr,x,g)
  raw[g]=(z-mm)/ss;ctx[g]=(mm,ss,n,use)
 scores={}
 for name,a in raw.items():
  for side,u in [('two',abs(a)),('risk',np.maximum(0,a*np.array([1,1,1,-1,1])))]:
   for f,agg in [('max',np.max),('mean',np.mean)]:scores[name+'_'+side+'_'+f]=agg(u,axis=1)
 return scores,raw,ctx
predictors=['net_margin','sales_growth','asset_growth']
def reg(tr,x):
 t=tr[predictors].values;z=x[predictors].values
 y=tr.ocf_assets.values
 # Compress signed ratios about zero with training dispersion. Preserve sign and ordering.
 s=scale(t)
 tf=np.arcsinh(t/s);zf=np.arcsinh(z/s)
 norm=StandardScaler().fit(tf)
 a=norm.transform(tf);b=norm.transform(zf)
 pred={'Median':np.full(len(x),np.median(y)),'OLS':LinearRegression().fit(t,y).predict(z)}
 for name,model in [('Huber',HuberRegressor(max_iter=1000)),('Ridge',Ridge(alpha=5)),('OLS_signed',LinearRegression())]:
  pred[name]=model.fit(a,y).predict(b)
 return pred
def forest(tr,x,fs,full):
 t=tr[fs].values;z=x[fs].values
 s=scale(t)
 opt=[('IF_raw',t,z,128,128,1.,seed),('IF_signed',np.arcsinh(t/s),np.arcsinh(z/s),128,128,1.,seed)]
 if full:
  tt=local(tr,tr,'peer');zz=local(tr,x,'peer')
  opt.extend([('IF_peer',(t-tt[0])/tt[1],(z-zz[0])/zz[1],128,128,1.,seed),('IF_affine',(t-t.mean(0))/t.std(0),(z-t.mean(0))/t.std(0),128,128,1.,seed)])
  for name,n,m,f,r in [('small',64,128,1.,seed),('subsample',128,64,1.,seed),('subset',128,128,.8,seed),('seed2',128,128,1.,29),('seed3',128,128,1.,73)]:opt.append(('IF_'+name,t,z,n,m,f,r))
  for j,k in enumerate(F):opt.append(('IF_drop_'+k,np.delete(t,j,axis=1),np.delete(z,j,axis=1),128,128,1.,seed))
 output={};attr={}
 for name,a,b,n,m,f,r in opt:
  model=IsolationForest(n_estimators=n,max_samples=min(len(t),m),max_features=f,random_state=r,n_jobs=1).fit(a)
  output[name]=-model.score_samples(b)
  if full and name in ('IF_raw','IF_signed','IF_peer'):
   orig=x.source.eq('real').values;real=b[orig];base=output[name][orig];med=np.median(a,axis=0)
   repl=np.tile(real,(len(fs),1))
   for j in range(len(fs)):repl[j*len(real):(j+1)*len(real),j]=med[j]
   attr[name]=(base+model.score_samples(repl).reshape(len(fs),-1)).T
 return output,attr
scenarios=['profit','cash','expansion','accrual','joint','prior_sales']
def inject(a,kind,strength,rng):
 z=a.copy()
 w=np.array([.02,.06,.15])[strength]*rng.uniform(.85,1.15,len(z))
 if kind=='profit':z[N]+=w*a[A]
 if kind=='cash':z[C]-=w*a[A]
 if kind=='expansion':z[A]*=1+3*w
 if kind=='accrual':
  z[N]+=w*a[A]*.65;z[C]-=w*a[A]*.65
 if kind=='joint':
  z[V]*=1+w;z[A]*=1+1.5*w;z[N]+=.45*w*a[A];z[C]-=.5*w*a[A]
 if kind=='prior_sales':z.prev_sales/=1+4*w
 z[F]=ratios(z)[F]
 return z
def simulation(a,offset):
 parts=[a.assign(source='real',scenario='real',size=-1,trial=-1)]
 # Identical perturbations for common keys across panel sensitivities
 import zlib
 for j,k in enumerate(scenarios):
  for level in range(3):
   for trial in range(3):
    g=np.random.default_rng(seed+offset+100*j+10*level+trial)
    keep=g.random(len(a))<.12
    if not keep.any():keep[0]=True
    b=inject(a.iloc[keep],k,level,g)
    parts.append(b.assign(source='synthetic',scenario=k,size=level,trial=trial))
 return pd.concat(parts,ignore_index=True)
