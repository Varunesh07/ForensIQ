"""Independent second verification stratum; no automated additions to corrections."""
from evidence import *
n=len(rows)
ca='total_current_assets';cl='total_current_liabilities'
pair('BIOCON','BIOCON',2023,286,'million',{ca:[25660,24022],cl:[6980,5909]},'Total current liabilities')
pair('ASHOKLEY','ASHOKLEY',2023,3,'crore',{ca:[11631.70,9443.51],cl:[11061.93,9535.51]},'Current liabilities')
pair('GLAND25','GLAND',2025,108,'million',{ca:[57669.64,45713.25],cl:[5237.65,4141.96]},'Current liabilities')
pair('INDIGO','INDIGO',2020,104,'million',{ca:[224114.58,181032.98],cl:[164105.12,79984.43],assets:[420484.56,250117.34]},'Total current liabilities')
pair('INDIGO','INDIGO',2020,105,'million',{rev:[357560.01,284967.72],pat:[-2481.59,1561.35]},'Revenue from operations')
pair('IND19','INDIGO',2019,100,'million',{assets:[250117.34,211293.4],ca:[181032.98,146314.97],cl:[79984.43,61229.86]},'Total current assets')
pair('IND19','INDIGO',2019,101,'million',{rev:[284967.72,230208.87],pat:[1561.35,22423.74]},'Revenue from operations')
pair('TCSresults','TCS',2025,17,'crore',{assets:[132788,121148],ca:[103163,94918],cl:[49182,43061]},'Audited Standalone Balance Sheet')
pair('TCSresults','TCS',2025,16,'crore',{rev:[214853,202359],pat:[48057,43559]},'Revenue from operations')
pair('TCSresults','TCS',2025,19,'crore',{'cfo':[40816,39142]},'operating activities')
pair('HUL','HINDUNILVR',2025,8,'crore',{assets:[78313,77076],ca:[20876,20284]},'Total - Current assets | Assets held for sale')
read('HUL','HINDUNILVR',2025,2025,8,'crore',{cl:15672},'Total - Current liabilities')
read('HUL','HINDUNILVR',2025,2025,9,'crore',{'cfo':11606},'Net cash flows generated from operating activities')
U.update(json.loads((E/'additional.json').read_text(encoding='utf-8-sig')))
U['KRBL24']='https://krblrice.com/wp-content/uploads/2024/08/KRBL-Annual-Report-2024.pdf'
# Verification held outside the threshold design for the additional microcap stratum.
for symbol,unit,pg,values in [
 ('KRBL','lakh',[158,159,160],[[621532,591704],[523738,496014],[83611,91891],[559381,538469],[47580,59545],[96035,22325]]),
 ('NEWGEN','lakh',[154,155,159],[[184121.17,151312.46],[142855.18,111555.60],[33923.50,28807.56],[135435.39,113611.93],[29327.29,23733.55],[17580.68,26386.95]]),
 ('GODREJAGRO','crore',[13,14,15],[[4373.28,3916.79],[1564.73,1556.97],[1561.99,1473.48],[7009.07,7087.79],[502.56,357.12],[809.27,592.92]]),
 ('RALLIS','crore',[103,103,105],[[2974.49,3003.45],[1865.53,1780.29],[968.74,1018.32],[2662.94,2648.38],[125.13,147.87],[295.11,269.07]]),
 ('VIPIND','crore',[114,115,116],[[1685.01,1856.56],[1058.28,1258.15],[851.39,949.88],[2169.66,2215.50],[-81.40,28.02],[263.57,-116.12]])]:
 pair(symbol,symbol,2025,pg[0],unit,dict(zip([assets,ca,cl],values[:3])),'Total current assets')
 pair(symbol,symbol,2025,pg[1],unit,dict(zip([rev,pat],values[3:5])),'Revenue from operations')
 pair(symbol,symbol,2025,pg[2],unit,{'cfo':values[5]},'operating activities')
read('KRBL24','KRBL',2024,2024,87,'lakh',{assets:591704,ca:496014,cl:91891,rev:538469,pat:59545},'TOTAL ASSETS')
read('KRBL24','KRBL',2024,2024,88,'lakh',{'cfo':22592},'operating activities')
pair('IND19','INDIGO',2019,102,'million',{'cfi':[-25360.51,-41596.33],'cff':[-5921.58,7659.55],'net_change_in_cash':[317.88,5094.26],'capex':[-17115.62,-12202.15]},'Net increase in cash and cash equivalents')
read('INDIGO','INDIGO',2020,2020,106,'million',{'cfi':-45669.07,'cff':-24074.84,'capex':-10872.15},'Net cash used in investing activities')
read('INDIGO','INDIGO',2020,2020,107,'million',{'net_change_in_cash':-310.90},'Net increase / (decrease)')
extra=pd.DataFrame(rows[n:])
for doc,g in extra.groupby('edition'):
 f=E/(doc+'.pdf')
 if not f.exists():
  f=E/(doc+'_transcription.csv')
  immutable(f,g[['url','page','excerpt','field','printed','unit','fy_end_year']].to_csv(index=False).encode())
 extra.loc[g.index,'artifact']=f.name
 extra.loc[g.index,'sha256']=sha(f.read_bytes())
part2=extra[extra.symbol.eq('INDIGO')&extra.field.isin(['cfi','cff','net_change_in_cash','capex'])].copy()
part2['reason']='printed INR million'
part2['confidence']=np.where(part2.vintage.eq('own'),'high for linked edition','comparative only')
part2['affected']=np.where(part2.field.eq('capex'),'fcf_margin','cash reconciliation')
assert len(part2)==12 and part2.result.eq('mismatch').all()
part2=part2[list(fix)]
immutable(R/'correction_ledger_part2.csv',part2.to_csv(index=False).encode())
immutable(R/'ledger_part2.sha256',(sha((R/'correction_ledger_part2.csv').read_bytes())+'  correction_ledger_part2.csv\n').encode())
fix=pd.concat([fix,part2],ignore_index=True)
v=pd.concat([v,extra],ignore_index=True)
save(v,'source_verification')
save(v.groupby(['symbol','field','vintage','old_status','result']).size().rename('n').reset_index(),'verification_groups')
print(extra[extra.result.eq('mismatch')][['symbol','fy_end_year','field','dataset','reported_crore']])
