"""Flag economically weak sales denominators. Preserve all candidate observations."""
from pathlib import Path
import pandas as pd,json,hashlib
R=Path(__file__).resolve().parents[1]
s=json.loads((R/'summary.json').read_text())
K=['symbol','basis','fy_end_year']
raw=pd.read_csv(R.parents[1]/'data/raw/Phddata/downloads/fin_core_wide.csv.gz',low_memory=False)
x=raw[~raw.duplicated(K,False)&raw.basis.eq('standalone')][K+['revenue_from_operations','other_income','total_income','total_assets']]
parts=[]
for name in ['fixed_five_B','fixed_five_C','dataset_B','dataset_C']:
 t=pd.read_csv(R/'samples'/(name+'.csv')).merge(x,on=K,validate='1:1')
 t['thin_sales']=t.revenue_from_operations.lt(.001*t.total_assets)
 t['other_income_dominates']=t.other_income.abs().gt(t.revenue_from_operations)
 t['income_context_missing']=t.other_income.isna()
 t['review_scope']=t.thin_sales|t.other_income_dominates
 t.to_csv(R/'samples'/(name+'_context.csv'),index=False)
 for filt,mask in [('all',t.symbol.notna()),('exclude_thin_for_sensitivity',~t.review_scope),('observed_other_income_and_sales_dominant',~t.review_scope&~t.income_context_missing)]:
  h=t[mask]
  parts.append([name,filt,len(h),h.symbol.nunique(),h.net_margin.min(),h.net_margin.median(),h.net_margin.max(),h.review_scope.sum(),h.income_context_missing.sum()])
summary=pd.DataFrame(parts,columns='panel test observations companies min_margin median_margin max_margin needing_review unknown_other_income'.split())
summary.to_csv(R/'margin_sensitivity.csv',index=False)
s['margin_context']=summary[summary.test.eq('all')].set_index('panel')[['needing_review','unknown_other_income']].to_dict('index')
(R/'summary.json').write_text(json.dumps(s,indent=2))
print(summary.to_string(index=False))
