import pandas as pd
import numpy as np
from pathlib import Path

pd.set_option('display.width', 250)
pd.set_option('display.max_columns', 80)
pd.set_option('display.max_rows', 200)
BASE = Path('data')

def rd(path, lyon=False):
    return pd.read_csv(BASE / path, sep=';' if lyon else ',', encoding='utf-8-sig' if lyon else 'utf-8', low_memory=False)
def frnum(s):
    return pd.to_numeric(pd.Series(s).astype(str).str.replace('\u00a0', '', regex=False).str.replace(' ', '', regex=False).str.replace(',', '.', regex=False), errors='coerce')
def ldate(s):
    return pd.to_datetime(s, dayfirst=True, format='mixed', errors='coerce')

fi = rd('finance/factures_idf_sage.csv'); fi['date_facture']=pd.to_datetime(fi['date_facture'], errors='coerce'); fi['date_echeance']=pd.to_datetime(fi['date_echeance'], errors='coerce'); fi['date_reglement']=pd.to_datetime(fi['date_reglement'], errors='coerce')
fl = rd('finance/factures_lyon_ebp.csv', True).rename(columns={'N° pièce':'numero','Date':'date_facture','Code client':'client_ref','Nature':'nature','Réf. bon':'intervention_id','Total HT':'montant_ht_s','Total TTC':'montant_ttc_s','Echéance':'date_echeance','Réglée le':'date_reglement','Relances':'nb_relances'})
fl['montant_ht']=frnum(fl['montant_ht_s']).round(2); fl['montant_ttc']=frnum(fl['montant_ttc_s']).round(2); fl['date_facture']=ldate(fl['date_facture']); fl['date_echeance']=ldate(fl['date_echeance']); fl['date_reglement']=ldate(fl['date_reglement']); fl['nature']=fl['nature'].str.lower()
ii = rd('interventions/interventions_idf.csv'); ii['debut_dt']=pd.to_datetime(ii['debut_intervention'], errors='coerce'); ii['date_dt']=ii['debut_dt'].dt.normalize()
il = rd('interventions/interventions_lyon.csv', True); il['visit_id']=il['N° bon']; il['date_dt']=ldate(il['Date interv']); il['saisi_dt']=ldate(il['Saisi le']); il['duree_min']=np.nan
# parse Lyon duration
def lyon_dur(x):
    if pd.isna(x): return np.nan
    s=str(x).strip()
    if 'h' in s:
        h,m=s.split('h'); return int(h)*60+int(m)
    try: return float(s)
    except: return np.nan
il['duree_min']=il['Durée'].map(lyon_dur)
cc = rd('contrats/contrats_maintenance.csv'); cc['date_debut']=pd.to_datetime(cc['date_debut'], errors='coerce'); cc['date_fin']=pd.to_datetime(cc['date_fin'], errors='coerce'); cc['dernier_renouvellement']=pd.to_datetime(cc['dernier_renouvellement'], errors='coerce')
parc = rd('parc/parc_equipements.csv')
pu = rd('interventions/pieces_utilisees.csv')
cat = rd('stock/catalogue_pieces.csv')

# parts cost/value per visit
cat['prix_vente_ht']=pd.to_numeric(cat['prix_vente_ht'], errors='coerce'); cat['prix_achat_ht']=pd.to_numeric(cat['prix_achat_ht'], errors='coerce')
pu = pu.merge(cat[['ref','libelle','prix_vente_ht','prix_achat_ht','famille','marque']], left_on='ref_piece', right_on='ref', how='left')
pu['val_vente']=pu['quantite']*pu['prix_vente_ht']; pu['val_achat']=pu['quantite']*pu['prix_achat_ht']
print('Parts used: rows', len(pu), 'unknown refs', pu['ref'].isna().sum(), 'visit ids', pu.intervention_id.nunique())
parts = pu.groupby('intervention_id').agg(n_parts=('ref_piece','size'), qt=('quantite','sum'), val_vente=('val_vente','sum'), val_achat=('val_achat','sum')).reset_index()

# contract coverage lookup by equipment
parc_c = parc[['equipement_id','contrat_id','agence','type','marque','date_mise_en_service','fluide','charge_kg']].copy()
parc_c['charge_kg_num']=frnum(parc_c['charge_kg'])
cc_dates = cc.set_index('contrat_id')[['date_debut','date_fin','statut','formule']]

def contract_covers(eq_ids, dates):
    """Return contract_id, covered(bool) for equipment list at visit dates."""
    cmap = parc_c.set_index('equipement_id')['contrat_id']
    cid = pd.Series(eq_ids).map(cmap).values
    out = pd.DataFrame({'cid': cid}, index=range(len(eq_ids)))
    out['date']=pd.Series(dates).values
    out = out.merge(cc_dates, left_on='cid', right_index=True, how='left')
    out = out.rename(columns={'formule':'cov_formule','statut':'cov_statut','date_debut':'cov_debut','date_fin':'cov_fin'})
    out['covered'] = (out['cid'].notna()) & (out['date']>=out['cov_debut']) & ((out['cov_fin'].isna()) | (out['date']<=out['cov_fin']))
    return out[['cid','cov_formule','cov_statut','covered']]

# IDF visits
cov_i = contract_covers(ii['equipement_id'], ii['debut_dt'])
ii = ii.join(cov_i)
inv_i = fi[fi.intervention_id.notna()][['intervention_id','numero','date_facture','montant_ht','contrat_id','date_echeance','date_reglement']].rename(columns={'numero':'facture_num','date_facture':'facture_date','montant_ht':'facture_ht','contrat_id':'facture_contrat'})
ii = ii.merge(inv_i, on='intervention_id', how='left')
ii = ii.merge(parts, on='intervention_id', how='left')
print('=== IDF visit coverage & invoicing ===')
print(pd.crosstab(ii['type'], ii['covered'], dropna=False))
print(ii[ii.statut=='terminee'].groupby(['type','covered'])['facture_ht'].agg(['count', lambda x: x.notna().mean(), 'sum']).round(1).to_string())

# expected out-of-contract value
def expected_oc(duration, part_val, travel_rate=79, labor_rate=92):
    # half-hour started, 1h minimum
    dur = np.maximum(pd.to_numeric(duration, errors='coerce').fillna(0), 0)
    hours = np.maximum(1.0, np.ceil(dur/30)/2)
    return travel_rate + labor_rate*hours + part_val.fillna(0)

ii['part_val'] = ii['val_vente'].fillna(0)
ii['expected_oc'] = np.where(ii['type'].isin(['depannage','revisite']), 79 + 92*np.maximum(1, np.ceil(ii['duree_sur_site_min'].clip(lower=0)/30)/2) + ii['part_val'],
                     np.where(ii['type']=='controle_etancheite', 145, 0))
# return visits never billed travel again:
ii.loc[ii['type']=='revisite','expected_oc'] = 92*np.maximum(1, np.ceil(ii['duree_sur_site_min'].clip(lower=0)/30)/2) + ii.loc[ii['type']=='revisite','part_val']
# client_absent out of contract pays travel fee
ii['expected_ca'] = np.where((ii['statut']=='client_absent') & (~ii['covered']), 79, 0)
ii['expected'] = np.where(ii['statut']=='terminee', ii['expected_oc'], np.where(ii['statut']=='client_absent', ii['expected_ca'], 0))

unbilled_i = ii[(ii['statut']=='terminee') & (ii['facture_ht'].isna()) & (~ii['covered'])]
print('\n=== IDF UNBILLED OUT-OF-CONTRACT ===')
print('count', len(unbilled_i), 'expected value', round(unbilled_i['expected_oc'].sum(),0))
print(unbilled_i.groupby('type').agg(n=('type','size'), val=('expected_oc','sum'), part_val=('part_val','sum'), median_dur=('duree_sur_site_min','median')).round(0).to_string())
print('by year:', unbilled_i.assign(y=unbilled_i['date_dt'].dt.year).groupby('y').agg(n=('type','size'), val=('expected_oc','sum')).round(0).to_string())
print('by resultat:', unbilled_i.groupby('resultat').agg(n=('type','size'), val=('expected_oc','sum')).round(0).to_string())
print('top clients:', unbilled_i.groupby('client_ref').agg(n=('type','size'), val=('expected_oc','sum')).sort_values('val',ascending=False).head(15).round(0).to_string())
print('unbilled client_absent out of contract count/value:', ((ii.statut=='client_absent') & (~ii.covered) & (ii.facture_ht.isna())).sum(), round(ii.loc[(ii.statut=='client_absent') & (~ii.covered) & (ii.facture_ht.isna()),'expected'].sum(),0))

# invoice vs expected for invoiced out-of-contract visits
invoiced_oc = ii[(ii['statut']=='terminee') & (ii['facture_ht'].notna()) & (~ii['covered'])].copy()
invoiced_oc['gap'] = invoiced_oc['facture_ht'] - invoiced_oc['expected_oc']
print('\nIDF invoiced out-of-contract: n', len(invoiced_oc), 'billed', round(invoiced_oc.facture_ht.sum(),0), 'expected', round(invoiced_oc.expected_oc.sum(),0), 'gap', round(invoiced_oc.gap.sum(),0))
print('underbilled share (<-1):', (invoiced_oc.gap < -1).mean().round(3), 'n', (invoiced_oc.gap<-1).sum(), 'sum gap', round(invoiced_oc.loc[invoiced_oc.gap<-1,'gap'].sum(),0))
print('overbilled share (>1):', (invoiced_oc.gap > 1).mean().round(3), 'n', (invoiced_oc.gap>1).sum(), 'sum gap', round(invoiced_oc.loc[invoiced_oc.gap>1,'gap'].sum(),0))
print(invoiced_oc.groupby('type')[['facture_ht','expected_oc','gap']].agg(['count','sum','median']).round(1).to_string())

# contract visits invoiced: check whether travel/labor charged
invoiced_c = ii[(ii['statut']=='terminee') & (ii['facture_ht'].notna()) & (ii['covered'])].copy()
print('\n=== IDF INVOICED CONTRACT VISITS ===')
print('n', len(invoiced_c), 'billed HT', round(invoiced_c.facture_ht.sum(),0))
print(invoiced_c.groupby(['cov_formule','type']).agg(n=('type','size'), billed=('facture_ht','sum'), median=('facture_ht','median'), parts=('part_val','sum')).round(1).to_string())
print('\nSample contract invoices without contrat_id on invoice:')
print(invoiced_c[invoiced_c.facture_contrat.isna()][['intervention_id','cov_formule','type','duree_sur_site_min','facture_ht','part_val']].head(20).to_string())
print('\nInvoice amount frequency contract invoices (top 20):')
print(invoiced_c['facture_ht'].round(2).value_counts().head(20).to_string())

# Lyon coverage
cov_l = contract_covers(il['Matériel'].where(il['Matériel'].str.startswith('EQ-')), il['date_dt'])
il = il.join(cov_l)
# client-level active contract fallback
cc_cli = cc.set_index('client_ref')[['contrat_id','date_debut','date_fin','statut','formule']]
client_has_contract = il['Code client'].map(cc.set_index('client_ref')['contrat_id'])
il['client_contract_id'] = client_has_contract
# fallback covered if no equip match and client contract covers date
tmp = il[['date_dt']].copy(); tmp['ccid']=client_has_contract.values
tmp = tmp.merge(cc_dates, left_on='ccid', right_index=True, how='left')
il['client_covered'] = (tmp['ccid'].notna()) & (tmp['date_dt'].values>=tmp['date_debut'].values) & ((tmp['date_fin'].isna().values) | (tmp['date_dt'].values<=tmp['date_fin'].values))
il['covered_client_or_eq'] = il['covered'] | ((~il['Matériel'].fillna('').str.startswith('EQ-')) & il['client_covered'])

inv_l = fl[fl.intervention_id.notna()][['intervention_id','numero','date_facture','montant_ht','date_echeance','date_reglement','nature']].rename(columns={'numero':'facture_num','date_facture':'facture_date','montant_ht':'facture_ht','nature':'facture_nature'})
il = il.merge(inv_l, left_on='visit_id', right_on='intervention_id', how='left')
il = il.merge(parts, left_on='visit_id', right_on='intervention_id', how='left') if 'intervention_id' in il.columns else il
print('\n=== LYON visit coverage & invoicing ===')
print(pd.crosstab(il['Type'], il['covered']))
print(pd.crosstab(il['Type'], il['covered_client_or_eq']))
il['part_val']=il['val_vente'].fillna(0)
il['expected_oc'] = np.where(il['Type'].isin(['DEP']), 69 + 86*np.maximum(1, np.ceil(il['duree_min'].fillna(0).clip(lower=0)/30)/2) + il['part_val'],
                     np.where(il['Type']=='RETOUR', 86*np.maximum(1, np.ceil(il['duree_min'].fillna(0).clip(lower=0)/30)/2) + il['part_val'],
                     np.where(il['Type']=='CTRL FLUIDE', 135, 0)))
il['expected'] = np.where(il['Etat']=='TERMINEE', il['expected_oc'], np.where(il['Etat']=='CLIENT ABSENT', np.where(~il['covered_client_or_eq'], 69, 0), 0))
unbilled_l = il[(il.Etat=='TERMINEE') & (il['facture_ht'].isna()) & (~il['covered_client_or_eq'])]
print('Lyon unbilled out-of-contract n', len(unbilled_l), 'expected value', round(unbilled_l.expected_oc.sum(),0))
print(unbilled_l.groupby('Type').agg(n=('Type','size'), val=('expected_oc','sum'), part=('part_val','sum'), med_dur=('duree_min','median')).round(0).to_string())
print('by year:', unbilled_l.assign(y=unbilled_l['date_dt'].dt.year).groupby('y').agg(n=('Type','size'), val=('expected_oc','sum')).round(0).to_string())

invoiced_l_oc = il[(il.Etat=='TERMINEE') & (il['facture_ht'].notna()) & (~il['covered_client_or_eq'])].copy()
invoiced_l_oc['gap']=invoiced_l_oc.facture_ht-invoiced_l_oc.expected_oc
print('\nLyon invoiced out-of-contract n', len(invoiced_l_oc), 'billed', round(invoiced_l_oc.facture_ht.sum(),0), 'expected', round(invoiced_l_oc.expected_oc.sum(),0), 'gap', round(invoiced_l_oc.gap.sum(),0))
print('underbilled share <-1:', (invoiced_l_oc.gap<-1).mean().round(3), 'n', (invoiced_l_oc.gap<-1).sum(), 'gap', round(invoiced_l_oc.loc[invoiced_l_oc.gap<-1,'gap'].sum(),0))
print(invoiced_l_oc.groupby('Type')[['facture_ht','expected_oc','gap']].agg(['count','sum','median']).round(1).to_string())

invoiced_l_c = il[(il.Etat=='TERMINEE') & (il['facture_ht'].notna()) & (il['covered_client_or_eq'])].copy()
print('\n=== LYON INVOICED CONTRACT VISITS ===')
print('n', len(invoiced_l_c), 'billed', round(invoiced_l_c.facture_ht.sum(),0))
print(invoiced_l_c.groupby(['Type']).agg(n=('Type','size'), billed=('facture_ht','sum'), median=('facture_ht','median'), parts=('part_val','sum')).round(1).to_string())
print('Invoice amount top values contract visits:')
print(invoiced_l_c['facture_ht'].round(2).value_counts().head(20).to_string())
print('\nLyon contract visits sample:')
print(invoiced_l_c[['visit_id','Type','cov_formule','duree_min','facture_ht','part_val']].head(30).to_string())

# save intermediate enriched data for later analyses
ii.to_pickle('analysis/out/ii_enriched.pkl')
il.to_pickle('analysis/out/il_enriched.pkl')
