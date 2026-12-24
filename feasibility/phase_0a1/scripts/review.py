"""Issuer-specific reconciliations, cumulative corrections, panel checks and statistics."""
import pandas as pd, numpy as np, json, hashlib
from pathlib import Path
R=Path(__file__).resolve().parents[1]; E=R/'evidence'
def load(name):return pd.read_csv(R/(name+'.csv'))
def save(x,name):x.to_csv(R/(name+'.csv'),index=False)
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
s=json.loads((R/'summary.json').read_text())
v=load('source_verification')
key=['symbol','basis','fy_end_year']
ledger=pd.concat([load('correction_ledger').assign(part=1),load('correction_ledger_part2').assign(part=2)])
save(ledger,'corrections_all')
# All numbers below are manually read in the units shown. See linked pages in the archived editions.
# Dataset precision is evaluated separately in recover.py.
examples=[]
def compare(doc,pg,unit,topic,parts,reported,decimals,detail):
 a=v[v.edition==doc].iloc[0]
 tolerance=(len(parts)+1)*.5*10**(-decimals)
 diff=round(sum(parts)-reported,7)
 examples.append([doc,pg,unit,topic,str(parts),reported,decimals,diff,tolerance,abs(diff)<=tolerance,detail,a.url,a.sha256])
compare('ASHOKLEY',3,'crore','assets including held for sale',[10888.01,11631.70,71.92],22591.63,2,'Omitting the separate disposal group leaves 71.92 unexplained.')
compare('HUL',8,'crore','assets including held for sale',[57414,20876,23],78313,0,'Core current assets include the additional 23. Current ratio withheld.')
compare('GLAND25','109-110','million','pre-FX cash movement',[10736.73,15781.98,-3395.44],23123.27,2,'A+B+C before FX')
compare('GLAND25','108-110','million','closing cash',[1162.05,23123.27,40.90],24326.22,2,'Opening plus movement plus currency translation')
compare('GLAND26',7,'million','pre-FX cash movement',[11352.33,-955.57,-3161.83],7234.93,2,'A+B+C before FX')
compare('GLAND26',7,'million','closing cash',[24326.22,7234.93,215.24],31776.39,2,'Opening plus movement plus currency translation')
compare('INDIGO','106-107','million','pre-FX cash movement',[69433.01,-45669.07,-24074.84],-310.90,2,'A global rescaling preserves this equality.')
compare('TATACHEM','63 and 152','crore','profit by scope',[671.82,6168.40],6840.22,2,'Continuing and discontinued PAT. Web transcription only.')
compare('DRREDDY',115,'million','income bridge',[118504,7432],125936,0,'Operating sales plus other income.')
save(pd.DataFrame(examples,columns='edition page unit test signed_components reported printed_decimals difference tolerance within_bound interpretation url evidence_sha256'.split()),'issuer_reconciliations')
# Source-field comparisons per audited input; keep missing extractions distinct from mismatches.
core=['total_assets','revenue_from_operations','profit_for_year','cfo','total_current_assets','total_current_liabilities']
audit=v[v.field.isin(core)].merge(ledger[key+['field','reported_crore']].rename(columns={'reported_crore':'override'}),on=key+['field'],how='left')
audit['effective']=audit.override.fillna(audit.dataset)
audit['after']=np.select([audit.effective.isna(),audit.effective.sub(audit.reported_crore).abs().lt(1e-6)],['absent','match'],'difference')
save(audit.groupby(['B','vintage','field','result','after']).size().rename('n').reset_index(),'effective_checks')
s['B_checked_core']=audit[audit.B].groupby(['vintage','after']).size().unstack(fill_value=0).T.to_dict()
q=load('verification_overlap').query("dataset=='B'")
s['B_all_inputs_any_vintage']=int(q.groupby(['symbol','year']).apply(lambda x:x.any_matches.eq(x.inputs).all()).sum())
cols=['sales_growth','net_margin','asset_growth','ocf_assets','accruals']
data=[]
for label in ['fixed_five_B','fixed_five_C','dataset_B','dataset_C']:
 t=load('samples/'+label)
 xs=cols+(['current_ratio'] if label.startswith('dataset') else [])
 # diagnostics only. No predictive model fitted.
 x=t[xs]
 std=(x-x.mean())/x.std()
 counts=t.groupby('symbol').size()
 run=t.sort_values('fy_end_year').groupby('symbol').fy_end_year.apply(lambda z:z.groupby(z.diff().ne(1).cumsum()).size().max())
 data.append([label,len(t),t.symbol.nunique(),int(counts.ge(3).sum()),int(run.ge(3).sum()),int(run.ge(5).sum()),int(t.fy_end_year.ge(2024).sum()),int(np.linalg.matrix_rank(std)),float(np.linalg.cond(std)),x.min().min(),x.max().max()])
 assert np.isfinite(x).all().all()
save(pd.DataFrame(data,columns='panel rows firms at_least_3 consecutive_3 consecutive_5 rows_2024_26 standardized_rank condition_number min_raw max_raw'.split()),'statistical_support')
s['confirmed_corrections']=ledger.groupby('reason').size().to_dict()
s['confidence']=ledger.groupby('confidence').size().to_dict()
s['all_ledger_firms']=ledger.symbol.nunique()
s['micro_own_checks']=v[v['sample'].eq('expanded')&v.vintage.eq('own')].symbol.nunique()
s['gl_scale_fields']=ledger[ledger.symbol.eq('GLAND')].field.unique().tolist()
s['C_entire_rows_no_exposure']=s['C']['rows']-s['C']['either_row_flag']
s['B_median_other']=s['B']['median_peers_ex_self']
s['source_cells_total']=len(v)
s['panel_input_checks']='Only displayed issuer cells were compared. Some overlap the correction set.'
s['source_evidence']=dict(pdfs=len(list(E.glob('*.pdf'))),web_transcriptions=len(list(E.glob('*transcription.csv'))))
allmeta=load('evidence_manifest')
urlmap={'equity.csv':'https://archives.nseindia.com/content/equities/EQUITY_L.csv','total.csv':'https://archives.nseindia.com/content/indices/ind_niftytotalmarket_list.csv','micro.csv':'https://archives.nseindia.com/content/indices/ind_niftymicrocap250_list.csv'}
urlmap.update(dict(zip(v.artifact,v.url)))
urlmap['co18.png']=urlmap['COFORGE.pdf']+'#page=18'
allmeta['source']=allmeta.artifact.map(urlmap).fillna('local acquisition metadata')
assert all(sha(E/f.artifact)==f.sha256 for f in allmeta.itertuples())
save(allmeta,'evidence_manifest')
(R/'summary.json').write_text(json.dumps(s,indent=2))
print(s['B_checked_core'],s['B_all_inputs_any_vintage'],s['confirmed_corrections'],s['confidence'],s['source_evidence'],s['all_ledger_firms'])
print(data)
