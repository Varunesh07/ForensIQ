from experiment import *
def read(name):return pd.read_csv(R/(name+'.csv'))
def timed(name):
 a=read(name)
 return a[a.design=='time']
methods=['Z_risk_mean','MAD_risk_mean','IF_signed','Huber_weak']
b=matrix()
verification=pd.concat([read('verification_sample'),read('case_cells'),read('targeted_followup')])
r=timed('real_anomaly_rankings')
def report():
 labels={'event':'Explained legitimate business event','review':'Potential financial concern requiring further investigation','unusual':'Financially valid unusual behaviour','unknown':'Inconclusive'}
 cases=read('masked_cases').merge(pd.read_csv(E/'masked_review.csv')).merge(read('case_key'))
 cases['initial']=cases.class_code.map(labels)
 cases['finding']=cases.initial
 for i in ['SPARC_2025','NSLNISP_2025']:
  cases.loc[cases.id.eq(i),'finding']=labels['unusual']
 cases['follow_up']=cases.id.map({'SPARC_2025':'NSE filing pp14/88/91 supports loss and operating cash use exceeding closing assets','NSLNISP_2025':'NSE results pp6–9 confirm rapid growth alongside loss and positive operating cash'})
 cases['matched_cells']=cases.id.map(verification.result.eq('match').groupby(verification.id).sum())
 cases['profit_less_cfo_crore']=cases[N]-cases[C]
 cases['source_table']='case_cells.csv by id'
 save(cases.join(r[r.model.isin(methods)].pivot(index='id',columns='model',values='rank').add_suffix('_rank'),on='id'),'real_case_investigations')
def correction():
 v=b.copy()
 mismatches=verification[verification.result=='mismatch']
 for a in mismatches.itertuples():
  assert a.field==N and a.unit=='crore' and v.at[a.id,Y]>=2024
  v.at[a.id,N]=float(a.printed)
 v[F]=ratios(v)[F]
 v['phase0b_pat_change']=v.index.isin(mismatches.id)
 save(v,'B5_PAT_v1')
 tr=v[v[Y]<=2022];test=v[v[Y]>=2024].assign(source='real')
 s=stat(tr,test)[0]
 s.update(forest(tr,test,F,False)[0])
 s['Huber_weak']=reg(tr,test)['Huber']-test.ocf_assets.values
 rows=[]
 for i in mismatches.id:
  for m in methods:
   a=r[(r.id==i)&(r.model==m)].iloc[0]
   score=pd.Series(s[m],index=test.index)
   rows.append([i,m,a.score,score[i],a['rank'],score.rank(method='first',ascending=False)[i],b.at[i,'net_margin'],v.at[i,'net_margin'],b.at[i,'accruals'],v.at[i,'accruals']])
 save(pd.DataFrame(rows,columns='id method before after rank_before rank_after margin_before margin_after accrual_before accrual_after'.split()),'correction_effect')
def explain(i):
 if i not in b.index:raise SystemExit('No standalone B5 observation for '+i)
 a=b.loc[i]
 def subset(n):
  z=timed(n)
  return z[z.id==i]
 ev=verification[verification.id==i]
 cases=read('real_case_investigations').set_index('id')
 step='Check the original statement lines and reconcile the prior-year comparative.'
 quality='No confirmed mismatch in available checks'
 reason='No case adjudication'
 if i in cases.index:
  c=cases.loc[i]
  reason=c.finding+' — '+(c.follow_up if pd.notna(c.follow_up) else c.interpretation)
  step=c.next_check
 if i=='SUVEN_2025':
  reason='Loss exceeds operating sales several times. Small sales amplify the margin. All six input checks agree.'
  step='Review research spending, other income and cash runway.'
 if i in ['TECHM_2025','NETWEB_2026']:quality='Restated comparatives differ from prior original. Rebase before interpreting growth.'
 if ev.result.eq('mismatch').any():
  quality='Hold financial alert. Total profit differs from the issuer statement.'
  step='Check the total PAT line, split continuing operations and rebase sales before review.'
  reason='Original scores below are affected by a confirmed extraction error.'
 out=dict(id=i,industry=a.industry,inputs_INR_crore=a[inputs].to_dict(),features=a[F].to_dict(),provenance=a[['basis','status','later','review_scope','corrected','qc_flags','pages','thin_sales','other_income_dominates']].to_dict(),quality=quality,verification=ev.result.value_counts().to_dict(),sources=ev[['field','edition','result','url','page']].to_dict('records'),assessment=reason,next_step=step)
 if a[Y]<2024:
  out['eligibility']='Outside chronological test. No out-of-sample ranking.'
  return out
 ctx=subset('reference_context').iloc[0]
 scores=r[(r.id==i)&r.model.isin(methods+['IQR_risk_mean','Tail_risk_mean'])].set_index('model')
 out['scores']=scores[['score','rank','above_cut']].to_dict('index')
 out['training_context']=ctx.drop(['id','design']).to_dict()
 out['signed_deviation']=subset('statistical_deviations').set_index('method')[F].to_dict('index')
 res=subset('residuals').set_index('model').loc['Huber']
 out['Huber']=res[['observed','expected','residual']].to_dict()
 delta=subset('forest_perturbations').set_index('model').loc['IF_signed',F].astype(float)
 out['IF_score_drop_at_median']=delta.to_dict()
 f=delta.abs().idxmax()
 out['interpretation']=f"Operating cash/assets {a.ocf_assets:.2%} versus Huber {res.expected:.2%}. Profit less operating cash is INR {a[N]-a[C]:,.2f} crore. Replacing {f} alone by its training median changes the forest score by {-delta[f]:+.4f}. This is a sensitivity check."
 return out
def clean(x):return json.loads(pd.Series(x).to_json(double_precision=12))
if __name__=='__main__':
 if len(sys.argv)==3:
  print(json.dumps(clean(explain(sys.argv[1].upper()+'_'+sys.argv[2])),indent=2))
 else:
  report();correction()
  examples=[clean(explain(k)) for k in ['ITC_2025','GRSE_2024','E2E_2025','NETWEB_2026']]
  dump(examples,'example_explanations')
  doc=['# Analyst walkthrough','Standalone INR crore, original B5. Rank 1 is most unusual among chronological test rows. Positive weak scores mean below fitted cash. Quality holds take priority. See example_explanations.json for individual source links and all deviations.']
  for x in examples:
   doc.extend(['## '+x['id'],x['quality'],x['assessment'],x['interpretation'],'Next check — '+x['next_step']])
   for key in ['inputs_INR_crore','features','provenance','verification','training_context','scores','Huber','IF_score_drop_at_median']:
    doc.append('**'+key.replace('_',' ')+'**\n\n'+' · '.join(k+' '+(str(round(v,5)) if isinstance(v,float) else str(v)) for k,v in x[key].items()))
  (R/'virtual_workflow_examples.md').write_text('\n\n'.join(doc),encoding='utf8')


