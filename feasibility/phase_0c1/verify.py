"""Read-only consistency checks for the saved Phase 0C.1 delivery."""
import csv, hashlib, math
from pathlib import Path

if not __debug__:
    raise RuntimeError('Assertions required')
base=Path(__file__).resolve().parent.parent
d=base/'phase_0c1/results'
def read(name):
    with (d/name).open(encoding='utf-8-sig',newline='') as stream:
        return list(csv.DictReader(stream))

for table,folder,col in [('inputs.csv',base,'path'),('manifest.csv',d,'file')]:
    for row in read(table):
        p=folder/row[col].replace(chr(92),'/')
        assert hashlib.sha256(p.read_bytes()).hexdigest()==row['sha256'],p

wide={r['id']:r for r in read('extended.csv')}
original={r['id']:r for r in read(base/'phase_0b/B5_PAT_v1.csv')}
assert set(wide)==set(original) and len(wide)==1082
quality={(r['id'],r['feature']):r for r in read('feature_checks.csv')}
cells={(r['symbol'],r['year'],r['field']):r['phase0a1_value'] for r in read('input_cells.csv')}
assert len(quality)==1082*26
for t in read('coverage.csv'):
    f=t['feature']
    selected=[r for r in wide.values() if r[f]]
    assert len(selected)==int(t['available'])
    assert len({r['symbol'] for r in selected})==int(t['companies'])
    for i,r in wide.items():
        q=quality[i,f]
        assert q['value']==r[f] and bool(r[f])==(q['reason']=='available')
        if r[f]:
            assert math.isfinite(float(r[f]))

for i,r in wide.items():
    old=original[i]
    for f in ['sales_growth','net_margin','asset_growth','ocf_assets','accruals','current_ratio']:
        assert (not old[f] and not r[f]) or math.isclose(float(old[f]),float(r[f]),abs_tol=1e-9)
    def check(field,expected):
        assert math.isclose(float(r[field]),expected,abs_tol=1e-9),(i,field)
    turnover=float(r['asset_turnover'])
    check('ROA',turnover*float(r['net_margin']))
    check('accruals',float(r['ROA'])-turnover*float(r['ocf_margin']))
    if r['ocf_closing_cl']:
        cl=float(cells[r['symbol'],r['fy_end_year'],'total_current_liabilities'])
        check('ocf_assets',float(r['ocf_closing_cl'])*cl/float(old['total_assets']))
        if r['current_ratio']:
            check('nwc_assets',(float(r['current_ratio'])-1)*cl/float(old['total_assets']))
    if r['fcf_margin']:
        check('fcf_margin',float(r['ocf_margin'])-float(r['capex_sales']))
    if r['cash_conversion']:
        assert float(old['profit_for_year'])>0
        check('cash_conversion',float(old['cfo'])/float(old['profit_for_year']))
for t in read('panels.csv'):
    rows=read(t['panel']+'.csv')
    assert len(rows)==int(t['rows']) and len({r['symbol'] for r in rows})==int(t['companies'])
    features=[k for k in rows[0] if (rows[0]['id'],k) in quality]
    assert len(features)==8
    expected=set()
    for i,r in wide.items():
        if not all(r[f] for f in features):
            continue
        if t['panel'].endswith('_screened') and any(quality[i,f][k]=='True' for f in features
                for k in ['scope_review','small_base','input_future']):
            continue
        expected.add(i)
    assert len(expected)==len(rows) and expected=={r['id'] for r in rows}
    assert all(all(wide[r['id']][k]==v for k,v in r.items()) for r in rows)
print('PASS: input/output hashes, 1082 IDs, 28132 feature decisions, coverage, financial identities and six panel memberships')
