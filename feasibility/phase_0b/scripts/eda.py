from base import *
import os
os.environ['MPLCONFIGDIR']=str(R/'.cache')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.stats import spearmanr
b=matrix()
b['exceptional']=np.select([b.exceptional_items.isna(),b.exceptional_items.abs().gt(.05*b[A])],['unknown','above_5pct_assets'],'other')
stats=[];corr=[]
for label,z in [('all',b),('scope_off',b[~b.review_scope]),('C5',b[~b.later]),('scope_only',b[b.review_scope])]+[('exceptional_'+k,a) for k,a in b.groupby('exceptional')]:
 for k in F:
  x=z[k];stats.append(dict(group=label,feature=k,n=x.count(),missing=x.isna().sum(),mean=x.mean(),median=x.median(),variance=x.var(),sd=x.std(),iqr=x.quantile(.75)-x.quantile(.25),mad=(x-x.median()).abs().median(),skew=x.skew(),excess_kurtosis=x.kurt(),**{'p'+str(p):x.quantile(p/100) for p in [0,1,5,10,25,75,90,95,99,100]}))
 for i,k in enumerate(F):
  for h in F[i+1:]:corr.append([label,k,h,len(z),z[k].corr(z[h]),z[k].corr(z[h],method='spearman')])
save(stats,'descriptive_statistics')
save(pd.DataFrame(corr,columns='group first second n pearson spearman'.split()),'financial_relationships')
for k in ['industry',Y]:
 save(b.groupby(k)[F].describe().stack(level=0).reset_index(),k+'_distributions')
save(b.groupby('symbol').agg(n=(Y,'size'),first=(Y,'min'),last=(Y,'max'),years=(Y,lambda x:','.join(map(str,sorted(x))))).reset_index(),'company_coverage')
b['avg_assets']=(b[A]+b.prev_assets)/2
save([dict(base=k,nonpositive=(b[k]<=0).sum(),small=(b[k]<.001*b[A]).sum(),minimum=b[k].min()) for k in [V,A,'avg_assets','prev_sales','prev_assets']],'denominators')
save(b[b.review_scope|b.exceptional.eq('above_5pct_assets')][['id',V,N,C,A,'other_income','exceptional_items','review_scope']+F],'financial_context')
plt.rcParams.update({'axes.spines.top':False,'axes.spines.right':False,'axes.titlelocation':'left','axes.titleweight':'bold','font.size':9})
def finish(name):
 plt.tight_layout();plt.savefig(R/'figures'/(name+'.png'),dpi=150);plt.close()
labels=['Sales growth','Net margin','Asset growth','Operating cash / assets','Accruals']
for typ in ['histograms','boxplots','trends']:
 fig,axs=plt.subplots(2,3,figsize=(12,6))
 for ax,k,title in zip(axs.flat,F,labels):
  ax.set_title(title)
  if typ=='histograms':
   ax.hist(np.arcsinh(b[k]*10),bins=42,color='#186a76');ax.set_xlabel('asinh(10 × ratio)')
  elif typ=='boxplots':
   ax.boxplot([b.loc[~b.review_scope,k],b.loc[b.review_scope,k]],tick_labels=['Regular','Scope review']);ax.set_yscale('symlog',linthresh=.1)
  else:
   g=b.groupby(Y)[k];ax.plot(g.median(),color='#186a76');ax.fill_between(g.median().index,g.quantile(.25),g.quantile(.75),color='#97caca',alpha=.6);ax.set_xlabel('Fiscal end • median and IQR')
 axs.flat[-1].axis('off');finish(typ)
fig,axs=plt.subplots(1,2,figsize=(11,4))
for ax,method in zip(axs,['pearson','spearman']):
 c=b[F].corr(method);ax.imshow(c,cmap='RdBu',vmin=-1,vmax=1);ax.set_xticks(range(5),F,rotation=35,ha='right');ax.set_yticks(range(5),F);ax.set_title(method.title())
 for i in range(5):
  for j in range(5):ax.text(j,i,f'{c.iloc[i,j]:.2f}',ha='center',va='center',color='white' if abs(c.iloc[i,j])>.6 else 'black')
finish('correlations')
fig,axs=plt.subplots(1,3,figsize=(12,4))
for ax,(k,h) in zip(axs,[('net_margin','ocf_assets'),('accruals','ocf_assets'),('sales_growth','asset_growth')]):
 for flag,color in [(False,'#186a76'),(True,'#c05626')]:
  a=b[b.review_scope==flag];ax.scatter(a[k],a[h],s=10,alpha=.55,c=color,label='Review' if flag else 'Regular')
 ax.set_xscale('symlog',linthresh=.1);ax.set_yscale('symlog',linthresh=.1);ax.set_xlabel(k);ax.set_ylabel(h)
axs[0].legend();finish('joint')
