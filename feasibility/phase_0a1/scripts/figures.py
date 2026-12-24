from pathlib import Path
import os,json
R=Path(__file__).resolve().parents[1]
os.environ['MPLCONFIGDIR']=str(R/'.cache')
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
s=json.loads((R/'summary.json').read_text())
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,'axes.labelcolor':'#173550','text.color':'#173550','axes.titleweight':'bold','axes.titlelocation':'left'})
blue='#215579';teal='#058171';gold='#a85d27'
fig,(ax,bx)=plt.subplots(1,2,figsize=(11.8,4.2),layout='constrained',gridspec_kw={'width_ratios':[1,1.3]})
a=pd.read_csv(R/'fixed_panel_comparison.csv').query("basis=='standalone' and min_history==1")
names=['5 features · B','5 features · C','6 features · B','6 features · C']
ax.barh(names,a.rows,color=[blue,teal,blue,teal],height=.65)
ax.invert_yaxis()
for i,n in enumerate(a.rows):ax.text(n+14,i,f'{n:,}',va='center',weight='bold')
ax.set_xlim(0,1300);ax.set_title('Complete standalone observations',pad=12);ax.set_xlabel('Company-years')
t=pd.DataFrame({k:v['year_counts'] for k,v in s.items() if k in ['A','B','C']})
for k,color in [('A',gold),('B',blue),('C',teal)]:bx.plot(t.index,t[k],label=k,marker='o',ms=4,lw=2,color=color)
bx.set_ylim(0,500);bx.grid(axis='y',alpha=.17);bx.set_title('Coverage by fiscal year end',pad=12);bx.set_xlabel('A allows partial coverage. B and C here require six features.')
bx.legend(ncol=3,loc='upper left',frameon=False)
fig.savefig(R/'coverage.png',dpi=160);plt.close(fig)
p=pd.read_csv(R/'feature_provenance.csv').set_index('feature').loc[['sales_growth','net_margin','asset_growth','ocf_assets','accruals','current_ratio']]
fig,ax=plt.subplots(figsize=(9.6,4),layout='constrained')
p.index=['Sales growth','Net margin','Asset growth','Operating cash / assets','Accruals','Current ratio']
ax.barh(p.index,p.exposed_rows,color='#d1dddF',height=.7,label='Any field on a required row')
ax.barh(p.index,p.exposed_inputs,color=gold,height=.42,label='Direct input to the feature')
for i,(_,r) in enumerate(p.iterrows()):ax.text(r.exposed_rows+35,i,f'{int(r.exposed_inputs):,} of {int(r.exposed_rows):,}',va='center',fontsize=9)
ax.invert_yaxis();ax.set_xlim(0,4200);ax.set_title('Explicit later-report exposure among retrospective calculations',pad=13)
ax.legend(ncol=2,loc='upper left',bbox_to_anchor=(0,-.09),frameon=False)
fig.savefig(R/'exposure.png',dpi=155);plt.close(fig)
