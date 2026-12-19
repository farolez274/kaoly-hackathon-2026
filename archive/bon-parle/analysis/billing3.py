import pandas as pd
import numpy as np
from pathlib import Path
pd.set_option('display.width',250); pd.set_option('display.max_columns',80); pd.set_option('display.max_rows',120)

ii = pd.read_pickle('analysis/out/ii_enriched.pkl')
il = pd.read_pickle('analysis/out/il_enriched.pkl')
fl = pd.read_csv('data/finance/factures_lyon_ebp.csv', sep=';', encoding='utf-8-sig')
def frnum(s):
    return pd.to_numeric(pd.Series(s).astype(str).str.replace('\u00a0','',regex=False).str.replace(' ','',regex=False).str.replace(',','.',regex=False), errors='coerce')
fl = fl.rename(columns={'N° pièce':'numero','Date':'date_facture','Code client':'client_ref','Nature':'nature','Réf. bon':'intervention_id','Total HT':'montant_ht_s','Total TTC':'montant_ttc_s','Echéance':'date_echeance','Réglée le':'date_reglement','Relances':'nb_relances'})
fl['montant_ht']=frnum(fl['montant_ht_s']).round(2)
fl['nature']=fl['nature'].str.lower()

# IDF: billed visits with contrat_id nonnull but covered False: invoice patterns
x = ii[(ii.statut=='terminee') & (ii.contrat_id.notna()) & (~ii.covered)]
print('IDF visits with recorded contrat_id but covered False:', len(x), 'invoiced', x.facture_ht.notna().sum(), 'invoiced amount', round(x.facture_ht.sum(),0))
print('invoice amount top:', x.facture_ht.dropna().round(2).value_counts().head(15).to_dict())
print('sample:')
print(x[x.facture_ht.notna()][['intervention_id','contrat_id','type','duree_sur_site_min','facture_ht','part_val']].head(20).to_string())
# compare with rate card expected: if invoice == travel+labor pattern => out-of-contract billing
print('contract status distribution of their contrat_id:', x.contrat_id.map(pd.read_csv('data/contrats/contrats_maintenance.csv').set_index('contrat_id')['statut']).value_counts(dropna=False).to_dict())

# IDF visits with no invoice and contrat_id nonnull (recorded contract) value expected parts/labor?
print('\nIDF no-invoice recorded contrat_id:', len(x[x.facture_ht.isna()]), 'types', x[x.facture_ht.isna()]['type'].value_counts().to_dict())

# LYON patterns
print('\n=== LYON invoice pattern analysis ===')
il['has_inv'] = il.facture_ht.notna()
# classify invoice amount as out-of-contract pattern: contains travel fee (69) plus multiples of 43 (86/2) plus parts; check modulo-ish
def oc_pattern(amt, part_val):
    if pd.isna(amt): return np.nan
    labor_part = amt - (part_val if pd.notna(part_val) else 0)
    # check if labor_part = 69 + 43*k (k>=2) for DEP or 43*k (k>=2) for RETOUR
    return round(labor_part,2)
il['amt_minus_parts']=il.apply(lambda r: round(r.facture_ht-(r.part_val or 0),2) if pd.notna(r.facture_ht) else np.nan, axis=1)
print('Matériel EQ share by covered:', pd.crosstab(il['Matériel'].fillna('').str.startswith('EQ-'), il['covered_client_or_eq']))
print('\nInvoice amount top overall for linked visits:')
print(fl[fl.intervention_id.notna()]['montant_ht'].round(2).value_counts().head(25).to_string())
print('\nBy coverage buckets (eq covered / client covered / both false), counts & median billed:')
il['bucket'] = np.select([il['covered'], (~il['covered'])&il['client_covered'], (~il['covered'])&(~il['client_covered'])], ['eq_contract','client_only_contract','no_contract'], default='unknown')
# fix: il has client_covered? check columns
print([c for c in il.columns if 'cover' in c or 'formule' in c or 'contract' in c])
if 'client_covered' not in il.columns:
    # derive from covered_client_or_eq minus covered
    il['client_covered'] = il['covered_client_or_eq'] & (~il['covered'])
print(il[il.Etat=='TERMINEE'].groupby(['Type','bucket'])['has_inv'].agg(['count','mean']).round(3).to_string())
print('\nInvoiced amounts by bucket/type:')
print(il[il.Etat=='TERMINEE'].groupby(['bucket','Type'])['facture_ht'].agg(['count','sum','median']).round(1).to_string())
print('\nInvoiced amount top for contract bucket:')
for b in ['eq_contract','client_only_contract','no_contract']:
    vc=il[(il.bucket==b)&(il.has_inv)]['facture_ht'].round(2).value_counts().head(12).to_dict()
    print(b, vc)
print('\nSample client_only_contract invoiced:')
print(il[(il.bucket=='client_only_contract')&(il.has_inv)][['visit_id','Code client','Matériel','Type','duree_min','cov_formule','client_contract_id','formule_client','part_val','facture_ht','montant_ht' if 'montant_ht' in il else 'facture_ht']].head(25).to_string())
