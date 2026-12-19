import pandas as pd
import numpy as np
from pathlib import Path

pd.set_option('display.width', 250); pd.set_option('display.max_columns', 80); pd.set_option('display.max_rows', 200)
BASE = Path('data')
def rd(path, lyon=False):
    return pd.read_csv(BASE / path, sep=';' if lyon else ',', encoding='utf-8-sig' if lyon else 'utf-8', low_memory=False)
def frnum(s):
    return pd.to_numeric(pd.Series(s).astype(str).str.replace('\u00a0','',regex=False).str.replace(' ','',regex=False).str.replace(',','.',regex=False), errors='coerce')
def ldate(s):
    return pd.to_datetime(s, dayfirst=True, format='mixed', errors='coerce')

ii = pd.read_pickle('analysis/out/ii_enriched.pkl')
il = pd.read_pickle('analysis/out/il_enriched.pkl')
# reload contracts/parc for formulas
cc = rd('contrats/contrats_maintenance.csv'); cc['date_debut']=pd.to_datetime(cc['date_debut'], errors='coerce'); cc['date_fin']=pd.to_datetime(cc['date_fin'], errors='coerce')
parc = rd('parc/parc_equipements.csv'); parc['charge_kg_num']=frnum(parc['charge_kg'])
pu = rd('interventions/pieces_utilisees.csv')
cat = rd('stock/catalogue_pieces.csv'); cat['prix_vente_ht']=pd.to_numeric(cat['prix_vente_ht']); cat['prix_achat_ht']=pd.to_numeric(cat['prix_achat_ht'])
pu = pu.merge(cat[['ref','prix_vente_ht','prix_achat_ht','famille','marque']], left_on='ref_piece', right_on='ref', how='left')
pu['val_vente']=pu.quantite*pu.prix_vente_ht; pu['val_achat']=pu.quantite*pu.prix_achat_ht
parts = pu.groupby('intervention_id').agg(n_parts=('ref_piece','size'), val_vente=('val_vente','sum'), val_achat=('val_achat','sum')).reset_index()

print('=== VALIDATE IDF CONTRACT COVERAGE EDGE CASES ===')
print('unbilled_i with recorded contrat_id non-null:', ((ii.statut=='terminee') & (ii.facture_ht.isna()) & (~ii.covered) & (ii.contrat_id.notna())).sum())
print('unbilled_i equipement_id null:', ((ii.statut=='terminee') & (ii.facture_ht.isna()) & (~ii.covered) & (ii.equipement_id.isna())).sum())
print('unbilled_i with contrat_id nonnull sample:')
print(ii[(ii.statut=='terminee') & (ii.facture_ht.isna()) & (~ii.covered) & (ii.contrat_id.notna())][['intervention_id','client_ref','equipement_id','contrat_id','type','date_dt']].head(10).to_string())
print('all visits: contrat_id nonnull but covered False:', ((ii.contrat_id.notna()) & (~ii.covered)).sum(), 'value?')
# if contrat_id recorded, treat as covered (contract relation existed)
ii['covered2'] = ii['covered'] | (ii['contrat_id'].notna())
print('unbilled after covered2:', ((ii.statut=='terminee') & (ii.facture_ht.isna()) & (~ii.covered2)).sum())
# recompute expected for covered2? show breakdown

print('\n=== IDF CONTRACT EXPECTED BILLABLE vs ACTUAL ===')
# expected billable for covered2 visits
ii['billable_parts'] = np.where(ii['cov_formule'].isin(['Essentiel','Confort']), ii['part_val'].fillna(0), 0)
# for vedettes with contrat_id recorded but coverage false, get formule from contract id
cform = cc.set_index('contrat_id')['formule']
ii['formule_eff'] = ii['cov_formule'].fillna(ii['contrat_id'].map(cform))
ii['billable_parts'] = np.where(ii['formule_eff'].isin(['Essentiel','Confort']), ii['part_val'].fillna(0), 0)
ii['billable_labor'] = np.where((ii['formule_eff']=='Essentiel') & (ii['type'].isin(['depannage'])), 92*np.maximum(1, np.ceil(ii['duree_sur_site_min'].clip(lower=0)/30)/2), 0)
ii['billable_exp'] = ii['billable_parts'] + ii['billable_labor']
cov_fin_i = ii[(ii.statut=='terminee') & (ii.covered2) & (ii.type.isin(['depannage','revisite']))].copy()
print('covered finished depannage/revisite:', len(cov_fin_i))
print('with invoice:', cov_fin_i.facture_ht.notna().sum(), 'without invoice:', cov_fin_i.facture_ht.isna().sum())
print('expected billable total', round(cov_fin_i.billable_exp.sum(),0), 'actual billed (invoiced)', round(cov_fin_i.facture_ht.sum(),0))
# among no invoice, expected >0
noinv_i = cov_fin_i[cov_fin_i.facture_ht.isna()]
print('NO INVOICE covered contract visits: n', len(noinv_i), 'expected billable', round(noinv_i.billable_exp.sum(),0),
      'with expected>0', (noinv_i.billable_exp>0).sum(), round(noinv_i.loc[noinv_i.billable_exp>0,'billable_exp'].sum(),0))
print(noinv_i.groupby(['formule_eff','type']).agg(n=('type','size'), exp=('billable_exp','sum')).round(0).to_string())
# among invoiced, gap expected vs billed
inv_i_c = cov_fin_i[cov_fin_i.facture_ht.notna()].copy()
inv_i_c['gap']=inv_i_c.facture_ht - inv_i_c.billable_exp
print('invoiced covered gap total', round(inv_i_c.gap.sum(),0), 'under <-1:', (inv_i_c.gap<-1).sum(), round(inv_i_c.loc[inv_i_c.gap<-1,'gap'].sum(),0), 'over >1:', (inv_i_c.gap>1).sum(), round(inv_i_c.loc[inv_i_c.gap>1,'gap'].sum(),0))
print(inv_i_c.groupby(['formule_eff','type']).agg(n=('type','size'), billed=('facture_ht','sum'), exp=('billable_exp','sum'), gap=('gap','sum')).round(0).to_string())
print('samples of unbilled expected>0:')
print(noinv_i[noinv_i.billable_exp>0][['intervention_id','client_ref','type','formule_eff','duree_sur_site_min','part_val','billable_exp']].head(15).to_string())

print('\n=== LYON CONTRACT EXPECTED BILLABLE vs ACTUAL ===')
cform = cc.set_index('contrat_id')['formule']
# Client contract id available in il? we created client_contract_id; add formule from client contract
il['formule_client'] = il['client_contract_id'].map(cform)
print('Lyon visits with formule_client nonnull:', il['formule_client'].notna().sum())
print('covered_client_or_eq:', il['covered_client_or_eq'].sum())
il['billable_parts'] = np.where(il['formule_client'].isin(['Essentiel','Confort']), il['part_val'].fillna(0), 0)
il['billable_labor'] = np.where((il['formule_client']=='Essentiel') & (il['Type']=='DEP'), 86*np.maximum(1, np.ceil(il['duree_min'].fillna(0).clip(lower=0)/30)/2), 0)
il['billable_exp'] = il['billable_parts'] + il['billable_labor']
cov_fin_l = il[(il.Etat=='TERMINEE') & (il.covered_client_or_eq) & (il.Type.isin(['DEP','RETOUR']))].copy()
print('covered finished DEP/RETOUR:', len(cov_fin_l), 'invoiced', cov_fin_l.facture_ht.notna().sum(), 'no invoice', cov_fin_l.facture_ht.isna().sum())
print('expected billable', round(cov_fin_l.billable_exp.sum(),0), 'billed', round(cov_fin_l.facture_ht.sum(),0))
noinv_l = cov_fin_l[cov_fin_l.facture_ht.isna()]
print('NO INVOICE:', len(noinv_l), 'expected>0', (noinv_l.billable_exp>0).sum(), 'value', round(noinv_l.loc[noinv_l.billable_exp>0,'billable_exp'].sum(),0))
print(noinv_l.groupby(['formule_client','Type']).agg(n=('Type','size'), exp=('billable_exp','sum')).round(0).to_string())
inv_l_c = cov_fin_l[cov_fin_l.facture_ht.notna()].copy()
inv_l_c['gap']=inv_l_c.facture_ht - inv_l_c.billable_exp
print('invoiced covered gap', round(inv_l_c.gap.sum(),0), 'under', (inv_l_c.gap<-1).sum(), round(inv_l_c.loc[inv_l_c.gap<-1,'gap'].sum(),0), 'over', (inv_l_c.gap>1).sum(), round(inv_l_c.loc[inv_l_c.gap>1,'gap'].sum(),0))
print(inv_l_c.groupby(['formule_client','Type']).agg(n=('Type','size'), billed=('facture_ht','sum'), exp=('billable_exp','sum'), gap=('gap','sum')).round(0).to_string())

print('\n=== IDF UNBILLED OUT-OF-CONTRACT after covered2 correction ===')
unb_i = ii[(ii.statut=='terminee') & (ii.facture_ht.isna()) & (~ii.covered2) & (ii.type.isin(['depannage','revisite','controle_etancheite']))]
print(len(unb_i), round(unb_i.expected_oc.sum(),0) if 'expected_oc' in unb_i else 'no expected_oc col')
print(unb_i.groupby('type').agg(n=('type','size')).to_string())
# expected_oc was not saved in pickle? check columns
print('cols ii:', [c for c in ii.columns if 'expect' in c])
