from verify import *
from correction import correct
policies="""sales_growth|core|S/S0 - 1|Shares revenue with both growth gaps. Check recast comparatives
net_margin|core|P/S|Total PAT may mix discontinued and continuing operations
ROA|descriptive|P/avg(A)|Margin times turnover
ROE|exploratory|P/avg(E)|Both equity dates positive. Attribution and equity scope uncertain
current_ratio|descriptive|CA/CL|Seasonality and held-for-sale scope. No debt inference
ocf_margin|descriptive|C/S|Same CFO as cash yield. No double counting
cash_conversion|exploratory|C/P|Positive PAT only. Explodes near zero
receivables_growth|specialized|R/R0 - 1|Current trade only. Exclude contract assets and other balances
inventory_growth|specialized|I/I0 - 1|Inventory-heavy business only. Check valuation policy
accruals|core|(P-C)/avg(A)|ROA less CFO/average assets. Timing is not proof of manipulation
asset_growth|core|A/A0 - 1|Acquisitions and fair value changes can dominate
receivable_days|exploratory|365 R/S|Closing balance and all sales approximation, not credit days
fcf_margin|exploratory|(C+K)/S|OCF margin less capex intensity. Nonpositive signed outflows only
tr_gap|specialized|R/R0 - S/S0|Compare only aligned maturities and revenue perimeters
stock_gap|specialized|I/I0 - S/S0|Sector, procurement cycle and restatements matter
ocf_assets|core|C/A|Closing capital raises can depress yield
days_change|exploratory|365 (R/S - R0/S0)|Same sales proxy in each year, no assumed credit sales
asset_turnover|specialized|S/avg(A)|Ridge cash predictor only. Margin times turnover equals ROA
equity_assets|descriptive|E/A|Funding share only. Does not measure interest-bearing debt
nwc_assets|descriptive|(CA-CL)/A|Shares both liquidity inputs with current ratio
ocf_closing_cl|exploratory|C/CL|Annual flow versus closing liability stock
pbt_margin|descriptive|T/S|Shares the margin denominator. Includes nonoperating items
finance_cost_sales|exploratory|F/S|Financing burden only. Not interest coverage
capex_sales|exploratory|-K/S|Cash purchase scope and sign require notes
inventory_assets|descriptive|I/A|Closing stock concentration, varies by operating model
receivables_assets|descriptive|R/A|Maturity bucket and closing assets must be verified"""
def features():
 a=read(C/'results/feature_selection.csv').set_index('feature')
 raw=read(O/'financial_cell_comparisons.csv')
 flags=read(Q/'feature_checks.csv')
 clean=read(D/'extended_C3_TR_v1.csv').set_index('id')
 verified=raw[raw.result=='confirmed match']
 out=[];wc=[];admission=[]
 gated={'ITC_2025','DBREALTY_2024','NETWEB_2026','TECHM_2025','SUVEN_2025'}
 for t,r in readings.iterrows():
  for k,n in [('receivables','tr_gap'),('inventory','stock_gap')]:
   req=['sales','prev_sales',k,'prior_'+k]
   selected=raw[(raw.id==t)&(raw.key==r.key)&raw.slot.isin(req)]
   if len(selected)!=4:continue
   values=selected.set_index('slot').normalized_crore
   if min(values['prev_sales'],values['prior_'+k])<=0:continue
   gap=values[k]/values['prior_'+k]-values.sales/values.prev_sales
   small=min(values['prior_'+k],values.prev_sales)<.001*corrected.loc[t,'total_assets']
   ok=selected.result.eq('confirmed match').all() and not small and t not in gated and not x.loc[t,'review_scope'] and pd.notna(x.loc[t,n])
   wc.append(dict(id=t,feature=n,source_gap=gap,original=x.loc[t,n],C3_value=clean.loc[t,n],small=small,same_edition_match=selected.result.eq('confirmed match').all(),source_supported_example=ok,key=r.key))
 save(wc,'working_capital_validation')
 names={'core':'Approved for core prototype screening','specialized':'Approved for specialized analytical modules','descriptive':'Approved for descriptive visualization only','exploratory':'Exploratory with explicit reliability warnings'}
 for row in policies.splitlines():
  k,role,formula,note=row.split('|')
  p=a.loc[k];f=flags[flags.feature==k].set_index('id')
  can=f.value.notna()&~f.input_future&~f.scope_review&~f.small_base&~f.index.isin(gated)
  # Two corrected current-bucket rows are retained separately for research review.
  if k in ['tr_gap','receivables_assets','receivables_growth','receivable_days','days_change']:
   can &= ~f.index.isin(['ASTRAMICRO_2025','ASTRAMICRO_2026'])
  ids=set(can[can].index)
  full=set()
  for t in readings.index:
   s,year=t.split('_')
   keys=[f'{s}_{int(year)-j}_{field}' for j,col in enumerate([p.current,p.prior]) if pd.notna(col) for field in col.split()]
   if set(keys)<=set(verified[verified.id==t].cell):full.add(t)
  if k in ['tr_gap','stock_gap','receivables_growth','inventory_growth']:
   gap='tr_gap' if k in ['tr_gap','receivables_growth'] else 'stock_gap'
   ids &= {r['id'] for r in wc if r['feature']==gap and r['source_supported_example']}
  admission.extend(dict(id=i,feature=k,role=role) for i in sorted(ids))
  out.append(dict(feature=k,role=role,status=names[role],formula=formula,dimension=p.dimension,current=p.current,prior=p.prior,
   available=int(p.available),available_companies=int(p.companies),candidate_available=clean[k].count(),eligible=len(ids),eligible_companies=x.loc[sorted(ids),'symbol'].nunique(),
   inherited_all_supported=int(p.all_inputs_supported),phase3_all_fields_matched=len(full),eligible_and_matched=len(ids&full),limitation=note,
   model_use={'core':'directional screening with provisional flags','specialized':'Ridge predictor' if k=='asset_turnover' else 'source-gated divergence check','descriptive':'display only','exploratory':'research only'}[role],
   missing='null, no fill',denominator='positive, hold below 0.001 closing assets',scope='standalone, consecutive for lags, hold known conflicts and later input repairs'))
 save(out,'final_feature_classification')
 admit=pd.DataFrame(admission)
 masks=admit.pivot(index='id',columns='feature',values='role').notna().reindex(x.index,fill_value=False)
 save(masks.reset_index(),'feature_eligibility',D)
 cfg=read(C/'results/feature_configurations.csv')
 for i,r in cfg.iterrows():
  panel=read(C/'datasets'/(r.config+'.csv'))
  admitted=masks.loc[panel.id,r.included.split()].all(axis=1)
  cfg.loc[i,'joint_filter_rows']=int(admitted.sum()) if r.config!='F0' else np.nan
  cfg.loc[i,'joint_filter_firms']=x.loc[admitted[admitted].index,'symbol'].nunique() if r.config!='F0' else np.nan
  cfg.loc[i,'role']={'F0':'archive','F1':'provisional core','F2':'research only','F3':'descriptive','F4':'descriptive','F5':'specialized only, test individual gaps separately','F6':'redundancy study only'}[r.config]
 save(cfg,'final_dataset_configurations')
 save(read(Q/'source_gaps.csv').assign(decision='deferred',reason='insufficient comparable field evidence for systematic coverage'),'unsupported_features')
 print(cfg[['config','joint_filter_rows','joint_filter_firms']].to_string(index=False))
 print(pd.DataFrame(wc).groupby('feature').source_supported_example.agg(['size','sum']))
 print(pd.DataFrame(out).groupby('role').size())
if __name__=='__main__':features()
