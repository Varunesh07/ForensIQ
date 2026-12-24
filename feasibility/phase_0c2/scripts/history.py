from models import *
from scipy.stats import theilslopes
def histories(x):
 rows=[];runs=[]
 for s,g in x.sort_values(Y).groupby('symbol'):
  chain=[];longest=0
  for _,r in g.iterrows():
   if chain and chain[-1][Y]+1!=r[Y]:chain=[]
   rec=dict(id=r.id,symbol=s,year=r[Y],partition=r.time,prior_consecutive=len(chain),later_chain=any(t.later for t in chain+[r]))
   if chain:
    p=chain[-1]
    rec['previous_id']=p.id
    for k,alias in [('net_margin','margin_drop'),('ocf_assets','cash_drop'),('asset_turnover','efficiency_drop'),('current_ratio','liquidity_drop')]:
     rec[alias]=p[k]-r[k]
    rec['burden_rise']=r.inventory_assets+r.receivables_assets-p.inventory_assets-p.receivables_assets
    rec['repeated_negative_cash']=int(max(p.ocf_assets,r.ocf_assets)<0)
    rec['repeat_positive_accruals']=int(min(p.accruals,r.accruals)>0)
    rec['prior_cash']=p.ocf_assets
    rec['persistent_cash_score']=-max(p.ocf_assets,r.ocf_assets)
    rec['cash_declines']=0
    for a,b in zip([r]+chain[::-1],chain[::-1]):
     if a.ocf_assets>=b.ocf_assets:break
     rec['cash_declines']+=1
   if len(chain)>=3:
    past=np.array([v.ocf_assets for v in chain[-5:]])
    rec['cash_below_median']=np.median(past)-r.ocf_assets
    rec['cash_lower_tail']=(past>r.ocf_assets).mean()
    rec['cash_prior_slope']=theilslopes(past).slope
    rec['cash_below_ewma']=pd.Series(past).ewm(alpha=.5,adjust=False).mean().iloc[-1]-r.ocf_assets
   rows.append(rec);chain.append(r);longest=max(longest,len(chain))
  runs.append(longest)
 return pd.DataFrame(rows),runs
if __name__=='__main__':
 x,m=datasets()
 h,runs=histories(x)
 ranks=read(O/'real_anomaly_rankings.csv').query("config=='F1' and design=='time' and model=='Zmax'").set_index('id')
 cut=read(O/'model_comparison.csv').query("config=='F1' and design=='time' and model=='Zmax' and part=='test'")['cut'].iloc[0]
 a=h.id.map(ranks.score);b=h.previous_id.map(ranks.score)
 h['repeated_Zmax']=((a>=cut)&(b>=cut)).astype(float).where(a.notna()&b.notna())
 save(h,'deterioration_analysis')
 save([dict(min_years=i,companies=sum(j>=i for j in runs)) for i in range(2,6)],'longitudinal_coverage')
 save([dict(indicator=k,prior_required=3 if k in ['cash_below_median','cash_lower_tail','cash_prior_slope','cash_below_ewma'] else 1,rows=h[k].count(),test=h.loc[h.partition=='test',k].count()) for k in h.columns[7:]],'history_support')
 # Paired two-year CFO shocks only when both years are held out.
 d=h[h.id.isin(ranks.index)&h.previous_id.isin(ranks.index)].sort_values('id').copy()
 d['cash']=d.id.map(x.set_index('id').ocf_assets)
 save(d.sort_values('persistent_cash_score',ascending=False),'persistent_ranking')
 rows=[]
 for level,w in enumerate([.02,.06,.15]):
  for trial in range(3):
   rng=np.random.default_rng(seed+900+10*level+trial)
   ix=np.flatnonzero(rng.random(len(d))<.12)
   shift=w*rng.uniform(.85,1.15,len(ix))
   # subtract shift times each year's closing assets from its CFO
   for model,base in [('current',-d.cash),('both_years',d.persistent_cash_score)]:
    scores=np.r_[base,base.iloc[ix]+shift]
    met=metrics(scores,len(d),0.)
    rows.append(dict(level=level,trial=trial,model=model,controls=len(d),positive=len(ix),**{k:v for k,v in met.items() if k!='f1'}))
 save(rows,'persistence_trials')
 print(len(d),pd.DataFrame(rows).groupby('model').ap.mean())

