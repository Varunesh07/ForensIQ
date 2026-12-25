from verify import *
outcomes={1:'Confirmed extraction or reporting inconsistency',2:'Valid unusual financial behaviour',3:'Explained exceptional business event',4:'Potential financial concern requiring further investigation',5:'Inconclusive due to insufficient evidence'}
names={'WEBELSOLAR':'Websol Energy System Limited','PDSL':'PDS Limited','NAUKRI':'Info Edge (India) Limited','NETWEB':'Netweb Technologies India Limited'}
def investigate():
 judges=pd.read_csv(E/'judgments.psv',sep='|',encoding='utf-8-sig').set_index('id')
 assert set(judges.index)==set(cases.index)
 scores=read(C/'results/real_anomaly_rankings.csv').query("design=='time' and config=='F1' and model=='RidgePlus_cash'").set_index('id')
 details={i['id']:i for i in js(C/'results/example_explanations.json')}
 obs=cases.join(judges).join(x[['tr_gap','stock_gap','receivables_growth','inventory_growth','asset_turnover']]).join(scores[['actual','expected','residual']])
 obs['outcome']=obs.code.map(outcomes)
 obs['company']=[names.get(s,js(F.parent/'data/raw/Phddata/data/f'/(s+'.json'))['name']) for s in obs.symbol]
 docs=read(O/'evidence_manifest.csv').set_index('key')
 comp=read(O/'financial_cell_comparisons.csv')
 flags=read(Q/'feature_checks.csv')
 fit=x[x.fy_end_year<=2022]
 core='sales_growth net_margin asset_growth ocf_assets accruals'.split()
 examples=[]
 for t,row in obs.iterrows():
  g=fit[fit.industry==row.industry]
  support=len(g)>=25 and g.symbol.nunique()>=8
  obs.loc[t,'local_rows']=len(g)
  obs.loc[t,'local_companies']=g.symbol.nunique()
  obs.loc[t,'reference']='industry 2018-22' if support else 'pooled 2018-22 (insufficient local support)'
  if not support:g=fit
  for k in core:
   obs.loc[t,'reference_'+k]=g[k].median()
   prior=row.previous_id
   if pd.notna(prior):obs.loc[t,'prior_'+k]=x.loc[prior,k]
  a=comp[comp.id==t]
  obs.loc[t,'source_keys']='|'.join(a.key.unique()) if len(a) else 'Unavailable'
  obs.loc[t,'source_pages']=' | '.join(f"{k} pp{docs.loc[k,'pages']}" for k in a.key.unique()) or 'Unavailable'
  obs.loc[t,'matched_slots']=a[a.result=='confirmed match'].slot.nunique()
  obs.loc[t,'comparison_issues']=' | '.join(dict.fromkeys(a.loc[a.result!='confirmed match','result'])) or ('none in checked lines' if len(a) else 'source unavailable')
  obs.loc[t,'model_context']=' | '.join(name for name in ['Zmax','Tail','IF_signed','RidgePlus_cash'] if row['rank_'+name]<=20) or 'outside four top-20 lists'
  obs.loc[t,'issue_flag']=bool(row.quality_review or row.review_scope or row.later or pd.notna(row.small_base_features) or not len(a) or any(a.result!='confirmed match') or not (a.edition=='own').any())
  obs.loc[t,'source_strength']='unavailable' if not len(a) else 'comparative only' if not (a.edition=='own').any() else 'own lines plus comparative where transcribed'
  obs.loc[t,'wc_warning']='Check both buckets, base and vintage before interpreting'
  obs.loc[t,'later_features']='|'.join(flags[(flags.id==t)&flags.input_future].feature)
  obs.loc[t,'zero_inputs']='|'.join(flags[(flags.id==t)&flags.zero_inputs.notna()].zero_inputs.unique())
  if t in ['E2E_2025','PTC_2024','BBOX_2026','ITC_2025','SUVEN_2025','TBOTEK_2026']:
   examples.append(dict(id=t,case=json.loads(obs.loc[t].to_json(double_precision=12)),analysis=details[t],evidence=json.loads(a.to_json(orient='records')),links={k:docs.loc[k,'url'] for k in a.key.unique()}))
 obs['review_state']='preliminary single review; independent adjudication pending'
 save(obs.reset_index(),'real_case_investigations')
 save(obs[['reason','code','outcome','source_strength','issue_flag','interpretation','limitation','question_1','question_2','review_state']].reset_index(),'investigation_outcomes')
 tab=pd.crosstab(obs.reason,obs.code).reindex(columns=range(1,6),fill_value=0)
 tab['total']=tab.sum(axis=1);tab['source_or_quality_flag']=obs.groupby('reason').issue_flag.sum()
 save(tab.reset_index(),'investigation_category_comparison')
 dump(examples,O/'example_explanations.json')
 print(tab.to_string())
 print(obs.outcome.value_counts())
 print('flags',obs.issue_flag.sum())
 print(obs[['source_strength','reference','issue_flag']].to_string())
if __name__=='__main__':investigate()
