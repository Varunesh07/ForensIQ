"""Manual statement transcriptions from issuer PDFs. PDF pages use one-based web reader anchors."""
import pandas as pd,json
from pathlib import Path
R=Path('feasibility/reports')
urls=[
 "https://www.infosys.com/investors/reports-filings/annual-report/annual/documents/infosys-ar-25.pdf",
 "https://www.tcs.com/content/dam/tcs/pdf/discover-tcs/investor-relations/faq/tcs-integrated-annual-report-2024-2025-2pager.pdf",
 "https://www.marutisuzuki.com/content/dam/arena-eds/corporate/pdf/company-reports/2017-2018/MSIL_AR_2017-18_HR.pdf",
 "https://www.ceat.com/content/dam/ceat/pdf/CEATinsides210825Spreadwebupload1.pdf",
 "https://www.wipro.com/content/dam/nexus/en/investor/annual-reports/2024-2025/Integrated-Annual-report-2024-2025.pdf",
 "https://www.shreecement.com/uploads/investors/Annual_Report_2025_2026.pdf",
 "https://www.vardhman.com/Document/Report/Financials/Annual/Vardhman%20Textiles%20Ltd/Annual_Report_2024-25.pdf",
 "https://media.britannia.co.in/2_annual_report_25_V1_Digital_FIN_Hires_1_SAP_b1a1c4c085.pdf",
 "https://www.cipla.com/sites/default/files/Cipla-AR-2024-25.pdf",
 "https://www.birlasoft.com/sites/default/files/resources/downloads/investors/annual-reports/annual-report-2024-25.pdf",
 "https://sunpharma.com/wp-content/uploads/2020/12/Download-complete-annual-report2.94MB.pdf",
 "https://assets.tridentindia.com/Final_Annual_Report_2023_24_8f17c9414b.pdf",
 "https://assets.tridentindia.com/Annual_report_2017_18_4ba0926750.pdf",
 "https://www.marutisuzuki.com/content/dam/arena-eds/corporate/pdf/company-reports/2024-2025/MSIL_IR_2024_25_HR.pdf"
]
p=Path('data/raw/Phddata')
d=pd.read_csv(p/'downloads/fin_core_wide.csv.gz',low_memory=False).merge(pd.read_csv(R/'triage.csv'),on=['symbol','basis','fy'],validate='1:1')
names=pd.read_json(p/'data/companies.json').set_index('s').n
look={s:(u,e) for s,u,e in json.loads((R/'lookup.json').read_text(encoding='utf-8-sig'))}
out=[]
def check(s,y,i,page,unit,cols,values,b='standalone',vintage=None):
 r=d[(d.symbol==s)&(d.fy_end_year==y)&(d.basis==b)].iloc[0]
 for f,v in zip(cols.split(),values,strict=True):
  val=r[f]
  diff=round(val-v*dict(crore=1,million=.1,lakh=.01)[unit],6) if v is not None else None
  status='unverified' if pd.isna(diff) else 'match' if abs(diff)<.00001 else 'mismatch'
  out.append([s,names[s],r.fy,b,f,val,v,unit,diff,urls[i] if i!=None else '',page,vintage or y,status,r.status,r.extreme,r.qc_flags,r.pages,look[s][0],'Not transcribed, selected assets only. NSE lookup '+look[s][1] if i==None else 'source cell missing' if pd.isna(val) else ''])
for y,j in [(2025,0),(2024,1)]:
 for b,offset,balances,earnings,cash in [
 ('standalone',0,[(124936,114950),(77168,70952),(26413,25152),(14265,8191)],[(136592,128933),(35441,35953),(25568,27234)],(29409,20787)),
 ('consolidated',80,[(148903,137814),(97099,89432),(31158,30193),(24455,14786)],[(162990,153670),(37608,35988),(26750,26248)],(35694,25210))]:
  for pg,cols,pairs in [(194,'total_assets total_current_assets trade_receivables cash_and_equivalents',balances),(196,'revenue_from_operations profit_before_tax profit_for_year',earnings),(203,'cfo',[cash])]:
   check('INFY',y,0,pg+offset,'crore',cols,[x[j] for x in pairs],b,2025)
 for s,i,pg,u,cols,pairs in [
 ('TCS',1,127,'crore','total_assets total_current_assets total_non_current_assets',[(132788,121148),(103163,94918),(29625,26230)]),
 ('MARUTI',13,157,'million','total_assets',[(1256202,1102848)]),
 ('CEATLTD',3,91,'lakh','total_assets',[(1109420,982845)]),
 ('WIPRO',4,173,'million','total_equity_and_liabilities',[(920401,816486)]),
 ('VTL',6,68,'crore','total_assets',[(11899.82,11486.52)]),
 ('BRITANNIA',7,89,'crore','total_assets',[(8019.72,8370.84)]),
 ('CIPLA',8,246,'crore','total_assets total_current_assets inventories trade_receivables total_equity',[(35565.72,31053.23),(18369.22,14857.84),(3607.12,3254.28),(3859.99,2681.75),(32099.24,27973.92)]),
 ('BSOFT',9,89,'million','total_equity_and_liabilities',[(21642.71,20180.81)])]:
  check(s,y,i,pg,u,cols,[x[j] for x in pairs],vintage=2025)
check('MARUTI',2018,2,134,'million','total_assets',[593701])
check('SHREECEM',2026,5,149,'crore','total_assets',[30095.13])
check('SHREECEM',2025,5,149,'crore','total_assets',[27755.90],vintage=2026)
check('SUNPHARMA',2018,10,75,'million','total_equity_and_liabilities total_equity total_current_liabilities',[339243.7,197701,122434.9])
check('TRIDENT',2024,11,103,'million','total_assets total_current_assets total_non_current_assets',[75222.7,26910.1,48312.6])
check('TRIDENT',2018,12,47,'million','total_assets trade_receivables cash_and_equivalents inventories',[62970.9,4777.6,473.8,9065.3])
urls.extend(['https://assets.tridentindia.com/TL_Annual_Report_FY_22_fdbd2f85d7.pdf','https://www.wipro.com/content/dam/nexus/staticsites/annual-report-2022/pdf/financial_statement.pdf'])
check('TRIDENT',2021,14,44,'million','total_assets',[57541.6],vintage=2022)
check('WIPRO',2022,15,10,'million','total_assets',[803828])
urls.append('https://assets.tridentindia.com/TL_Annual_Report_FY_22_e09093d90b.pdf')
check('TRIDENT',2021,14,44,'million','profit_for_year',[3457.4],vintage=2022)
check('TRIDENT',2021,16,47,'million','cfo',[4991.1],vintage=2022)
check('WIPRO',2022,15,16,'million','profit_for_year cfo',[121353,72405])
look['GLAND']=('','direct issuer lookup')
urls.extend(['https://glandpharma.com/images/Gland%20Pharma_AR%2024-25_0408%20%28spread%29.pdf','https://glandpharma.com/images/Standalone_Financial_Results_for_Q4_FY26.pdf'])
check('GLAND',2025,17,109,'million','cfo',[10736.73])
check('GLAND',2026,18,7,'million','cfo',[11352.33])
a=pd.DataFrame(out,columns='symbol company fy basis field dataset_crore original unit difference_crore annual_report_url pdf_page report_end result validation extreme qc_flags source_pages lookup blocker'.split())
a['evidence']=a.apply(lambda r:'none' if not r.annual_report_url else 'own year' if int(r.fy[-4:])==r.report_end else 'later comparative',axis=1)
a.loc[(a.symbol=='GLAND')&(a.fy=='2025-2026'),'evidence']='own year audited results'
a.to_csv(R/'annual_report_verification.csv',index=False)
print(pd.crosstab(a.evidence,a.result),a.groupby(['symbol','fy']).ngroups)
print(a[a.result=='mismatch'].iloc[:,:9].to_string(index=False))



