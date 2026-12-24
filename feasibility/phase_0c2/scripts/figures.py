from analyze import *
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.titlelocation':'left','axes.titleweight':'bold','axes.titlepad':14,'axes.labelcolor':'#334858','text.color':'#142f43','axes.prop_cycle':plt.cycler(color=['#12786e','#204970','#cd6436','#81629d','#be9925'])})
figdir=R/'figures'
def finish(n,title,x='',y=''):
 plt.title(title);plt.xlabel(x);plt.ylabel(y)
 plt.tight_layout();plt.savefig(figdir/(n+'.png'),dpi=155,bbox_inches='tight');plt.close()
def chart():
 x,_=datasets()
 z=x[x.time=='train']
 plt.figure(figsize=(8,5))
 plt.scatter(z.net_margin,z.ocf_assets,c='#12786e',alpha=.55,s=16)
 plt.xscale('symlog',linthresh=.1);plt.yscale('symlog',linthresh=.1)
 plt.axhline(0,lw=.6,color='grey');plt.axvline(0,lw=.6,color='grey')
 finish('relationships','Earnings and cash yield • training observations','Net margin, symmetric log scale','Operating cash / closing assets, symmetric log scale')
 fs=load('feature_selection').feature.tolist()
 plt.figure(figsize=(11,9))
 plt.imshow(z[fs].corr('spearman',min_periods=15),vmin=-1,vmax=1,cmap='BrBG')
 plt.xticks(range(26),fs,rotation=90,fontsize=8);plt.yticks(range(26),fs,fontsize=8);plt.colorbar(shrink=.72)
 finish('redundancy','Pairwise Spearman correlation • training only')
 m=load('model_comparison').query("part=='test' and config=='F1'")
 names=['Random','PCA_log','SVM1_log','LOF35_log','RidgePlus_cash','IF_signed','Zmean','Tail','Zmax']
 table=m.pivot(index='model',columns='design',values='ap')
 for family in ['SVM','LOF']:
  table.loc[family+' selected']=table[table.index.str.startswith(family)].max()
 table.loc[['Random','PCA_log','SVM selected','LOF selected']+names[4:]].plot.barh(figsize=(8,5))
 finish('performance','Five corrected ratios • original six interventions','Mean average precision')
 t=load('anomaly_type_performance').query("config=='F1' and design=='time'")
 a=t.pivot_table(index='model',columns='scenario',values='ap').loc[names]
 plt.figure(figsize=(9,5));plt.imshow(a,cmap='GnBu',aspect='auto',vmin=.08,vmax=.39)
 plt.xticks(range(len(a.columns)),a.columns);plt.yticks(range(len(a)),a.index)
 for i,j in np.ndindex(a.shape):plt.text(j,i,f'{a.iloc[i,j]:.3f}',ha='center',va='center',color='white' if a.iloc[i,j]>.27 else '#102438')
 finish('types','Chronological average precision by intervention')
 u=load('scenario_scope').query("design=='time' and scope=='all' and config!='F1'")
 u.pivot(index='config',columns='model',values='delta').plot.barh(figsize=(9,5))
 plt.axvline(0,color='grey',lw=.7)
 finish('ablation','Change from matched five-ratio controls • panel-specific shocks','AP difference within panel')
 a=load('alert_budget_analysis').query("design=='time' and model in ['IF_signed','Tail','Zmax','RidgePlus_cash'] and budget in ['5','10','20','50']")
 a.pivot(index='real_volume',columns='model',values='synthetic_recall').plot(marker='o',figsize=(8,5))
 plt.gca().yaxis.set_major_formatter(PercentFormatter(1))
 finish('budgets','Synthetic recall at fixed review capacity','Records reviewed per trial','Mean recall')
 h=load('deterioration_analysis').query("partition=='test' and prior_consecutive>=3").sort_values('cash_drop',ascending=False)
 plt.figure(figsize=(8,5))
 for i,r in enumerate(h.drop_duplicates('symbol').head(3).itertuples()):
  a=x[(x.symbol==r.symbol)&x[Y].between(r.year-3,r.year)].sort_values(Y)
  plt.plot(range(-3,1),a.ocf_assets,marker='o',label='Example '+str(i+1))
 plt.legend();plt.xticks(range(-3,1));plt.axhline(0,color='grey',lw=.7)
 finish('histories','Large one-year cash declines • selected examples','Years relative to selected observation','Operating cash / closing assets')
if __name__=='__main__':chart()

