"""Offline Phase 0C.1. Python 3.13 standard library. Run with assertions enabled."""
import csv, gzip, hashlib, math
from pathlib import Path
from collections import defaultdict

if not __debug__:
    raise RuntimeError("Assertions are required")
root = Path(__file__).resolve().parent
a, b = [root.parent / d for d in ('phase_0a1','phase_0b')]
out = root / 'results'
out.mkdir(exist_ok=True)

def records(p):
    with (gzip.open if p.suffix == '.gz' else open)(p,'rt',encoding='utf-8-sig',newline='') as stream:
        yield from csv.DictReader(stream)

def save(name, data):
    with (out/(name+'.csv')).open('w',encoding='utf-8',newline='') as stream:
        writer = csv.DictWriter(stream,fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def key(r):
    return r['symbol'],int(r['fy_end_year'])

def yes(r,k):
    assert r[k] in ('True','False'),(k,r[k])
    return r[k]=='True'

def near(x,y):
    return math.isclose(float(x),float(y),abs_tol=1e-9,rel_tol=1e-9)

checks = ['verification_sample','case_cells','targeted_followup']
inputs = [a/n for n in ('field_quality.csv.gz','feature_quality.csv.gz','feature_values.csv','feature_provenance.csv')]
inputs += [b/(n+'.csv') for n in ['matrix','B5_PAT_v1']+checks]
def snapshot():
    return {p:sha(p) for p in inputs}
before = snapshot()
for p in [b/'manifest.csv',b/'prior_sources.csv']:
    for r in records(p):
        path = b/r['path'] if 'path' in r else root.parents[1]/Path(r['file'].replace(chr(92),'/'))
        assert sha(path)==r['sha256'],path
save('inputs',[dict(path=p.relative_to(root.parent),sha256=h) for p,h in before.items()])
panel = list(records(b/'B5_PAT_v1.csv'))
keys = {key(r) for r in panel}
assert len(keys)==len(panel)==1082 and len({s for s,y in keys})==335
needed = keys | {(s,y-1) for s,y in keys}
def subset(p, keep=keys):
    for r in records(a/p):
        if r['basis']=='standalone' and key(r) in keep:
            yield r

fields = {}
for r in subset('field_quality.csv.gz',needed):
    k = (*key(r),r['field'])
    assert k not in fields
    fields[k] = r
quality = {(*key(r),r['feature']):r for r in subset('feature_quality.csv.gz')}
values = {key(r):r for r in subset('feature_values.csv')}
prior = {key(r):r for r in records(b/'matrix.csv')}
assert keys==set(values)==set(prior)
provenance = {r['feature']:r for r in records(a/'feature_provenance.csv')}
core = 'sales_growth net_margin asset_growth ocf_assets accruals'.split()
blocked = ['debt_equity','interest_cover','debt_change']
source = defaultdict(list)
for n in checks:
    for r in records(b/(n+'.csv')):
        if r['basis']!='standalone' or r['edition']!='original':
            continue
        s,y = r['id'].rsplit('_',1)
        f = r['field']
        field = {'prev_sales':'revenue_from_operations','prev_assets':'total_assets'}.get(f,f)
        source[s,int(y)-int(f.startswith('prev_')),field].append(r)

S,P,A,C,E,B,L,R,I,K,T,F = ('revenue_from_operations profit_for_year total_assets cfo total_equity '
    'total_current_assets total_current_liabilities trade_receivables inventories capex profit_before_tax finance_costs').split()
# Each definition lists current fields, lagged fields, numerator and positive denominators.
extra = {
    'asset_turnover':([S,A],[A],'operating revenue / average assets'),
    'equity_assets':([E,A],[],'total equity / assets'),
    'nwc_assets':([B,L,A],[],'(current assets - current liabilities) / assets'),
    'ocf_closing_cl':([C,L],[],'CFO / closing current liabilities'),
    'pbt_margin':([T,S],[],'profit before tax / operating revenue'),
    'finance_cost_sales':([F,S],[],'finance costs / operating revenue'),
    'capex_sales':([K,S],[],'negative signed capex / operating revenue'),
    'inventory_assets':([I,A],[],'inventory / assets'),
    'receivables_assets':([R,A],[],'trade receivables / assets'),
}
names = [n for n in provenance if n not in blocked]+list(extra)
explore = set('receivables_growth inventory_growth receivable_days fcf_margin tr_gap stock_gap days_change inventory_assets receivables_assets capex_sales finance_cost_sales pbt_margin'.split())
catalog = []
for n in names:
    if n in extra:
        now,lag,formula = extra[n]
    else:
        z = provenance[n]
        now,lag,formula = z['current'].split(),z['prior'].split(),'Phase 0A.1 revised_feature_dictionary.md'
    catalog.append(dict(feature=n,current=' '.join(now),prior=' '.join(lag),formula=formula,
        role='core' if n in core else 'exploratory' if n in explore else 'sensitivity'))
save('dictionary',catalog)
wide, audit, cells, changes = [],[],[],[]
for r in panel:
    s,y = key(r)
    assert r['basis']=='standalone'
    old = prior[s,y]
    changed = yes(r,'phase0b_pat_change')
    assert changed == (not near(old[P],r[P]))
    if changed:
        assert any(z['result']=='mismatch' and near(z['printed'],r[P]) for z in source[s,y,P])
        changes.append(dict(id=r['id'],original=old[P],revised=r[P]))
    def v(f,j=0):
        if f==P and not j:
            return float(r[P])
        x = fields[s,y-j,f]['value']
        return float(x) if x else None
    for f in [S,P,A,C]:
        assert near(fields[s,y,f]['value'],old[f]) and near(v(f),r[f])
    assert near(v(A,1),r['prev_assets']) and near(v(S,1),r['prev_sales'])
    avg = (v(A)+v(A,1))/2
    # Tuples hold numerator, primary denominator, additional small-base checks.
    def calc(n):
        if n=='sales_growth': return v(S)-v(S,1),v(S,1)
        if n=='net_margin': return v(P),v(S)
        if n=='asset_growth': return v(A)-v(A,1),v(A,1)
        if n=='ocf_assets': return v(C),v(A)
        if n=='accruals': return v(P)-v(C),avg
        if n=='ROA': return v(P),avg
        if n=='ROE': return v(P),(v(E)+v(E,1))/2,v(E),v(E,1)
        if n=='current_ratio': return v(B),v(L)
        if n=='ocf_margin': return v(C),v(S)
        if n=='cash_conversion': return v(C),v(P)
        if n=='receivables_growth': return v(R)-v(R,1),v(R,1)
        if n=='inventory_growth': return v(I)-v(I,1),v(I,1)
        if n=='receivable_days': return 365*v(R),v(S)
        if n=='fcf_margin': return v(C)+v(K),v(S)
        if n in ('tr_gap','stock_gap'):
            f = R if n=='tr_gap' else I
            return v(f)/v(f,1)-v(S)/v(S,1),1e0,v(f,1),v(S,1)
        if n=='days_change': return 365*(v(R)/v(S)-v(R,1)/v(S,1)),1e0,v(S),v(S,1)
        if n=='asset_turnover': return v(S),avg
        if n=='equity_assets': return v(E),v(A)
        if n=='nwc_assets': return v(B)-v(L),v(A)
        if n=='ocf_closing_cl': return v(C),v(L)
        if n=='pbt_margin': return v(T),v(S)
        if n=='finance_cost_sales': return v(F),v(S)
        if n=='capex_sales': return -v(K),v(S)
        if n=='inventory_assets': return v(I),v(A)
        if n=='receivables_assets': return v(R),v(A)
        raise KeyError(n)
    w = {k:r[k] for k in ['id','symbol','basis','fy_end_year','industry','status','review_scope','later','phase0b_pat_change']}
    for d in catalog:
        n = d['feature']
        refs = [(s,y-j,f) for j,k in enumerate(['current','prior']) for f in d[k].split()]
        rows = [fields[k] for k in refs]
        future = any(yes(t,'future') for t in rows)
        direct = True
        zeros = []
        for k,t in zip(refs,rows):
            if v(k[2],y-k[1])==0:
                zeros.append(str(k[1])+':'+k[2])
            evidence = source[k]
            matched = any(z['result']=='match' and near(z['dataset_crore'],v(k[2],y-k[1])) for z in evidence)
            supported = yes(t,'verified') or matched
            if changed and k[2]==P:
                supported = True
            direct &= supported
        why = ''
        if any(not t['value'] for t in rows): why='missing_input'
        elif any(not yes(t,'higher') for t in rows): why='field_quality'
        elif n in ('fcf_margin','capex_sales') and v(K)>0: why='capex_sign'
        elif n=='finance_cost_sales' and v(F)<0: why='finance_cost_sign'
        elif n=='ROE' and min(v(E),v(E,1))<=0: why='nonpositive_equity'
        elif n in ('tr_gap','stock_gap') and v(d['prior'].split()[0],1)<=0: why='nonpositive_base'
        elif n not in extra and not yes(quality[s,y,n],'higher') and not (n=='cash_conversion' and changed):
            why='prior_feature_gate'
        x,small = None,False
        if not why:
            num,den,*other = calc(n)
            if min([den]+other)<=0:
                why='nonpositive_base'
            else:
                x=num/den
                assert math.isfinite(x)
                bases=other if n in ('tr_gap','stock_gap','days_change') else [den]+other
                small=min(bases)<0.001*v(A)
        if n not in extra and not (changed and P in d['current'].split()):
            previous=values[s,y]['high_'+n]
            assert (x is None)==(previous==''),(s,y,n,why,previous)
            if x is not None: assert near(x,previous),(s,y,n,x,previous)
        if n in core: assert near(x,r[n])
        w[n]=x
        audit.append(dict(id=r['id'],feature=n,value=x,reason=why or 'available',input_future=future,
            small_base=small,zero_inputs='|'.join(zeros),all_inputs_supported=direct and x is not None,
            pat_override=changed and P in d['current'].split(),scope_review=yes(r,'review_scope')))
    wide.append(w)
assert len(changes)==2
save('pat_changes',changes)
save('extended',wide)
save('feature_checks',audit)
for k,t in sorted(fields.items()):
    if k[:2] in keys or k[2] in (S,A,E,R,I):
        cells.append(dict(symbol=k[0],year=k[1],field=k[2],phase0a1_value=t['value'],higher=t['higher'],
            later=t['future'],verified=t['verified'],corrected=t['corrected'],
            phase0b_checks='|'.join(sorted({z['result'] for z in source[k]}))))
save('input_cells',cells)
support=[]
for f in sorted({k[2] for k in fields}):
    sample=[fields[s,y,f] for s,y in keys]
    high=[t for t in sample if yes(t,'higher')]
    support.append(dict(field=f,populated=sum(bool(t['value']) for t in sample),
        higher=len(high),higher_zero=sum(float(t['value'])==0 for t in high),
        higher_negative=sum(float(t['value'])<0 for t in high),
        verified_higher=sum(yes(t,'verified') for t in high)))
save('field_support_0a1',support)
borrow=['current_borrowings','non_current_borrowings']
gaps=[]
for n,fs,need in [
    ('debt_equity',borrow+[E],'Complete interest-bearing debt reconciliation including current maturities, lease policy and equity scope'),
    ('debt_change',borrow+[E],'Same reconciled debt and positive equity at both comparable fiscal closes'),
    ('interest_cover',[T,F],'EBIT bridge and separately disclosed interest expense excluding non-interest finance charges'),
    ('quick_ratio',[B,I,L],'Aligned liquid asset breakdown excluding prepayments and other illiquid current assets'),
    ('cash_ratio',[L],'Unrestricted cash and equivalents plus consistent liability totals'),
    ('inventory_days',[I],'Comparable cost of goods sold and average inventories'),
    ('credit_sales_days',[R],'Net credit sales and verified comparable trade receivables')]:
    joint=sum(all(yes(fields[s,y,f],'higher') for f in fs) for s,y in keys)
    gaps.append(dict(feature=n,current_fields_checked=' '.join(fs),joint_current_higher=joint,
        computed=0,required_evidence=need))
save('source_gaps',gaps)
coverage=[]
for n in names:
    group=[t for t in audit if t['feature']==n]
    ok=[t for t in group if t['value'] is not None]
    coverage.append(dict(feature=n,available=len(ok),pct=round(100*len(ok)/len(panel),2),
        companies=len({t['id'].rsplit('_',1)[0] for t in ok}),
        later=sum(t['input_future'] for t in ok),small=sum(t['small_base'] for t in ok),
        with_zero_input=sum(bool(t['zero_inputs']) for t in ok),
        all_inputs_supported=sum(t['all_inputs_supported'] for t in ok),
        no_later_scope_or_small=sum(not (t['input_future'] or t['scope_review'] or t['small_base']) for t in ok)))
save('coverage',coverage)
flags={(t['id'],t['feature']):t for t in audit}
summary=[]
for label,add in [('liquidity',['current_ratio','nwc_assets','ocf_closing_cl']),
                  ('capital',['ROE','equity_assets','asset_turnover']),
                  ('working_capital',['tr_gap','stock_gap','days_change'])]:
    ns=core+add
    complete=[r for r in wide if all(r[n] is not None for n in ns)]
    reduced=[r for r in complete if r['review_scope']=='False' and all(
        not flags[r['id'],n][f] for n in ns for f in ('input_future','small_base'))]
    cols=list(wide[0])[:9]+ns
    for suffix,subset_rows in [('',complete),('_screened',reduced)]:
        summary.append(dict(panel=label+suffix,rows=len(subset_rows),companies=len({r['symbol'] for r in subset_rows})))
        save(label+suffix,[{k:r[k] for k in cols} for r in subset_rows])
save('panels',summary)
assert before==snapshot()
save('manifest',[dict(file=p.name,sha256=sha(p)) for p in sorted(out.glob('*.csv')) if p.name!='manifest.csv'])
print(summary)
