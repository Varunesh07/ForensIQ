from verify import *
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import importlib.metadata as metadata
def release():
 table=read(O/'final_feature_classification.csv')
 lines=['# Final feature dictionary','',
 'All money inputs use INR crore and the standalone perimeter. S is operating sales, P total annual profit after tax, C CFO, A closing total assets, E equity, CA and CL current assets and liabilities. R is current trade receivables, I inventory, K signed nonpositive capital purchases, T profit before tax and F finance costs. A suffix 0 means the immediately preceding comparable fiscal year. avg uses opening and closing balances, both positive. Units are fractions or multiples except the two days fields.','',
 'Missing stays null. Require positive denominators and hold component bases below 0.1% of closing assets. Keep negative earnings and cash flows. Receipt of a reported zero requires a label check. Exclude rows under scope review, identified later repairs, tiny bases and known edition conflicts from clean screens. Do not apply the corrected Astra extension until reviewed. All unverified but otherwise eligible rows remain provisional. No interpolation.','',
 'Available is the original 0C.1 count. Eligible applies the proposed per-feature gates. For exploratory features it only identifies analyzable records. Matched counts observations with matching input lines in this targeted review before gate exclusions, possibly from comparative columns. Counts are not accuracy estimates. Receivable and inventory growth and their gaps also need a common-edition four-input check. Show financial model roles only as defined in FINAL_MODEL_SPECIFICATION.md.','',
 '| Feature | Formula | Role | Available | Eligible | Eligible firms | Matched | Limitation |','|---|---|---|---:|---:|---:|---:|---|']
 for r in table.itertuples():lines.append(f'| {r.feature} | {r.formula} | {r.role} | {r.available} | {r.eligible} | {r.eligible_companies} | {r.phase3_all_fields_matched} | {r.limitation} |')
 lines+=['','Astra C3_TR_v1 changes two receivables balances. FY26 now has an arithmetically calculable growth and gap. The panel eligibility table retains a hold pending review. A zero count for matched means no full source confirmation in this selection, not confirmed error. See results/final_feature_classification.csv for input and usage details.','',
 'Deferred measures remain debt/equity, debt change, interest coverage, quick ratio, cash ratio, inventory days and credit-sales days. Their evidence requirements are in results/unsupported_features.csv. Do not construct debt service coverage from incomplete cash or debt data.']
 (R/'FINAL_FEATURE_DICTIONARY.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
 source=read(O/'financial_cell_comparisons.csv')
 unique=source[source.count_once]
 inv=read(O/'real_case_investigations.csv')
 ev=read(O/'evidence_manifest.csv')
 data=read(O/'final_dataset_configurations.csv')
 outcomes=inv.outcome.value_counts().to_dict()
 summary=dict(phase='0C.3',verdict=3,decision='Proceed with the five-feature prototype and evidence-gated extensions',input_rows=len(x),input_companies=x.symbol.nunique(),core_gate_rows=int(data.loc[data.config=='F1','joint_filter_rows'].item()),core_gate_companies=int(data.loc[data.config=='F1','joint_filter_firms'].item()),source_documents=len(ev),documents=ev.groupby(['status','document_type']).size().rename('count').reset_index().to_dict('records'),issuers=unique.symbol.nunique(),issuer_years=len(unique[['symbol','fy']].drop_duplicates()),comparisons=len(source),distinct_cells=len(unique),cell_results=unique.result.value_counts().to_dict(),investigations=len(inv),outcomes=outcomes,feature_roles=table.role.value_counts().to_dict(),correction_version='C3_TR_v1',historical_metrics_unchanged=True,phase1_started=False)
 dump(summary,R/'summary.json')
 (R/'requirements.txt').write_text('# Python '+sys.version.split()[0]+'\n'+''.join(k+'=='+metadata.version(k)+'\n' for k in ['numpy','pandas','matplotlib','requests','pymupdf']),encoding='utf8')
 fig,axes=plt.subplots(1,2,figsize=(11,4.7))
 for ax,k,title in zip(axes,['tr_gap','stock_gap'],['Trade receivables','Inventory']):
  z=read(O/'working_capital_validation.csv')
  z=z[z.feature==k].sort_values('source_gap')
  z=z[z.source_supported_example]
  vals=100*z.source_gap
  ax.barh(z.id,vals,color=['#13746f' if a<=0 else '#c86531' for a in vals])
  ax.axvline(0,color='#444',lw=.7)
  ax.set_xscale('symlog',linthresh=50)
  ax.set_title(title,loc='left',fontweight='bold')
  ax.spines[['top','right']].set_visible(False)
  ax.tick_params(labelsize=8)
 fig.suptitle('Source comparisons before final eligibility checks',fontweight='bold')
 fig.supxlabel('Balance growth minus operating sales growth (percentage points, symmetric log scale)',fontsize=9)
 fig.tight_layout();fig.savefig(R/'figures/working_capital.png',dpi=160);plt.close()
 a=read(O/'investigation_category_comparison.csv').set_index('reason')
 chart=a[['1','2','3','4','5']].copy()
 chart.columns=['Data inconsistency','Unusual','Event','Follow-up','Inconclusive']
 ax=chart.plot.barh(stacked=True,figsize=(10,4.6),color=['#893651','#277699','#198579','#cc7733','#a1aaba'])
 ax.set_xticks([0,1,2,3]);ax.set_xlabel('Selected company-years');ax.set_ylabel('')
 ax.set_title('Preliminary review outcomes by selection group',loc='left',fontweight='bold')
 ax.legend(loc='center left',bbox_to_anchor=(1,0.5),frameon=False)
 ax.spines[['top','right']].set_visible(False)
 plt.tight_layout();plt.savefig(R/'figures/outcomes.png',dpi=155);plt.close()
if __name__=='__main__':release()
