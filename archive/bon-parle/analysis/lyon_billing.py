import pandas as pd, numpy as np
pd.set_option('display.width',250); pd.set_option('display.max_columns',80); pd.set_option('display.max_rows',120)
il = pd.read_pickle('analysis/out/il_enriched.pkl')
il['has_inv']=il.facture_ht.notna()
il['client_covered'] = il['covered_client_or_eq'] & (~il['covered'])
# eq_contract bucket expected using cov_formule
b = il[(il.Etat=='TERMINEE') & (il.Type.isin(['DEP','RETOUR'])) & (il.covered)].copy()
cand = pd.read_csv('data/contrats/contrats_maintenance.csv').set_index('contrat_id')['formule']
# cov_formule from coverage already there
b['formule'] = b['cov_formule']
b['billable_parts'] = np.where(b['formule'].isin(['Essentiel','Confort']), b['part_val'].fillna(0), 0)
b['billable_labor'] = np.where((b['formule']=='Essentiel') & (b['Type']=='DEP'), 86*np.maximum(1, np.ceil(b['duree_min'].fillna(0).clip(lower=0)/30)/2), 0)
b['expected'] = b['billable_parts']+b['billable_labor']
print('Lyon eq-contract finished DEP/RETOUR:',len(b),'invoiced',b.has_inv.sum(),'noinv',(~b.has_inv).sum(),'expected',round(b.expected.sum(),0),'billed',round(b.facture_ht.sum(),0))
print(b.groupby(['formule','Type']).agg(n=('Type','size'), inv=('has_inv','sum'), billed=('facture_ht','sum'), exp=('expected','sum')).round(0).to_string())
noinv=b[~b.has_inv]
print('\nno invoice expected>0:', (noinv.expected>0).sum(), round(noinv.loc[noinv.expected>0,'expected'].sum(),0))
print(noinv.groupby(['formule','Type']).agg(n=('Type','size'), exp=('expected','sum')).round(0).to_string())
inv=b[b.has_inv].copy(); inv['gap']=inv.facture_ht-inv.expected
print('\ninvoiced gap:',round(inv.gap.sum(),0),'under', (inv.gap<-1).sum(), round(inv.loc[inv.gap<-1,'gap'].sum(),0),'over', (inv.gap>1).sum(), round(inv.loc[inv.gap>1,'gap'].sum(),0))
print(inv.groupby(['formule','Type']).agg(n=('Type','size'), billed=('facture_ht','sum'), exp=('expected','sum'), gap=('gap','sum')).round(0).to_string())
print('\nsamples overbilled:')
print(inv[inv.gap>1][['visit_id','formule','Type','duree_min','part_val','facture_ht','expected','gap']].head(30).to_string())
print('\nInvoice amount patterns for eq-contract by formule:')
for f in ['Essentiel','Confort','Premium']:
    print(f, inv[inv.formule==f]['facture_ht'].round(2).value_counts().head(15).to_dict())

# client_only bucket: classify amount minus parts as out-of-contract pattern (69+43k), contract labor pattern (43k k>=2), or parts-only
c = il[(il.Etat=='TERMINEE') & (il.Type.isin(['DEP','RETOUR'])) & (il.client_covered) & (il.has_inv)].copy()
c['base']=c.facture_ht-c.part_val.fillna(0)
def klass(x):
    if pd.isna(x): return 'nan'
    r=round(x,2)
    if r==0: return 'parts_only'
    # 69 + 43k or 69+43k+parts
    # multiples of 43 (86=43*2, 129=43*3, 172=43*4, 215=43*5, 258=43*6)
    if abs(r-69)>0.01 and abs((r)/43 - round(r/43))<0.01 and r>=86: return 'labor_contract_pattern'
    if r>=155 and abs((r-69)/43 - round((r-69)/43))<0.01: return 'travel_plus_labor_OC_pattern'
    return 'other'
c['pattern']=c.base.map(klass)
print('\nclient_only_contract bucket patterns:', c.pattern.value_counts().to_dict())
print('sum by pattern:', c.groupby('pattern')['facture_ht'].agg(['count','sum']).round(0).to_dict('index'))
print('sample OC pattern:', c[c.pattern=='travel_plus_labor_OC_pattern'][['visit_id','Code client','client_contract_id','formule_client','Type','duree_min','part_val','facture_ht']].head(15).to_string())
print('formule distribution of OC pattern:', c[c.pattern=='travel_plus_labor_OC_pattern']['formule_client'].value_counts(dropna=False).to_dict())
print('contract active status for client contracts:', il.drop_duplicates('client_contract_id').set_index('client_contract_id').index.to_series().map(pd.read_csv('data/contrats/contrats_maintenance.csv').set_index('contrat_id')['statut']).value_counts().to_dict())
