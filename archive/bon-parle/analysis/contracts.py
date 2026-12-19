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
    return pd.to_numeric(s.astype(str).str.replace('\u00a0', '', regex=False).str.replace(' ', '', regex=False).str.replace(',', '.', regex=False), errors='coerce')
def ldate(s):
    return pd.to_datetime(s, dayfirst=True, format='mixed', errors='coerce')

fi = rd('finance/factures_idf_sage.csv')
fl = rd('finance/factures_lyon_ebp.csv', True)
ii = rd('interventions/interventions_idf.csv')
il = rd('interventions/interventions_lyon.csv', True)
cc = rd('contrats/contrats_maintenance.csv')
parc = rd('parc/parc_equipements.csv')
pu = rd('interventions/pieces_utilisees.csv')
cat = rd('stock/catalogue_pieces.csv')

fl = fl.rename(columns={'N° pièce':'numero','Date':'date_facture','Code client':'client_ref','Nature':'nature','Réf. bon':'intervention_id','Total HT':'montant_ht_s','Total TTC':'montant_ttc_s','Echéance':'date_echeance','Réglée le':'date_reglement','Relances':'nb_relances'})
fl['montant_ht'] = frnum(fl['montant_ht_s']).round(2)
fl['montant_ttc'] = frnum(fl['montant_ttc_s']).round(2)
fl['date_facture'] = ldate(fl['date_facture'])
fl['date_echeance'] = ldate(fl['date_echeance'])
fl['date_reglement'] = ldate(fl['date_reglement'])
fl['nature'] = fl['nature'].str.lower()

fi['date_facture'] = pd.to_datetime(fi['date_facture'], errors='coerce')
fi['date_echeance'] = pd.to_datetime(fi['date_echeance'], errors='coerce')
fi['date_reglement'] = pd.to_datetime(fi['date_reglement'], errors='coerce')

print('=== DATE RANGES PARSED ===')
for n, s in [('il.Date demande', il['Date demande']), ('il.Date interv', il['Date interv']), ('il.Saisi le', il['Saisi le']), ('fl.Date', fl['date_facture']), ('ii.debut', ii['debut_intervention']), ('fi.date', fi['date_facture'])]:
    if n.startswith('il'):
        d = ldate(s)
    else:
        d = pd.to_datetime(s, errors='coerce')
    print(n, d.min(), d.max(), 'nulls', d.isna().sum())

print('\n=== FACTURES IDF: contrat_id presence by nature ===')
print(fi.groupby('nature')['contrat_id'].agg(['count', 'size', lambda x: x.notna().sum()]).rename(columns={'<lambda_0>':'nonnull'}))
print('\nIDF intervention invoices sample with contrat_id:')
print(fi[fi.nature == 'intervention'][['numero','date_facture','client_ref','nature','intervention_id','contrat_id','montant_ht','tva','montant_ttc']].head(20).to_string())
print('\nIDF intervention invoices contrat_id nonnull share:', fi[fi.nature == 'intervention']['contrat_id'].notna().mean())

print('\n=== IDF interventions contrat_id vs type ===')
print(pd.crosstab(ii['type'], ii['contrat_id'].notna()))
print('\n=== INV invoice linked contrat_id vs visit contrat_id ===')
m = fi[fi.intervention_id.notna()].merge(ii[['intervention_id','contrat_id','type','client_ref','equipement_id']], on='intervention_id', how='left', suffixes=('_inv','_vis'))
print(pd.crosstab(m['contrat_id_inv'].notna(), m['contrat_id_vis'].notna()))
print('both nonnull and equal:', ((m['contrat_id_inv'].notna()) & (m['contrat_id_inv'] == m['contrat_id_vis'])).sum())
print(m[['contrat_id_inv','contrat_id_vis']].drop_duplicates().head(20))

print('\n=== CONTRACTS ===')
cc['date_debut'] = pd.to_datetime(cc['date_debut'], errors='coerce')
cc['date_fin'] = pd.to_datetime(cc['date_fin'], errors='coerce')
cc['dernier_renouvellement'] = pd.to_datetime(cc['dernier_renouvellement'], errors='coerce')
print(cc.groupby(['statut','formule']).agg(n=('contrat_id','size'), sum_prix=('prix_annuel_ht','sum'), mean_prix=('prix_annuel_ht','mean')).round(0).to_string())
print('\nContract reconduction x statut:')
print(pd.crosstab(cc['reconduction'], cc['statut']))
print('\nContract date_fin null vs statut:')
print(pd.crosstab(cc['statut'], cc['date_fin'].notna()))
print('\nActive contracts price vs list model (base + per_equip*nb):')
list_price = {'Essentiel': 480, 'Confort': 890, 'Premium': 1450}
per_eq = {'Essentiel': 60, 'Confort': 110, 'Premium': 190}
cc['list_price'] = cc['formule'].map(list_price) + cc['formule'].map(per_eq) * cc['nb_equipements']
cc['dev_pct'] = (cc['prix_annuel_ht'] / cc['list_price'] - 1) * 100
act = cc[cc.statut == 'actif']
print('Active dev% stats:', act['dev_pct'].describe(percentiles=[.05,.1,.25,.5,.75,.9,.95]).round(1).to_dict())
print('Active >10% below list:', (act.dev_pct < -10).sum(), 'sum annual gap to list:', round((act.list_price - act.prix_annuel_ht)[act.dev_pct < -10].sum(),0))
print('Active >10% above list:', (act.dev_pct > 10).sum())
print('Active below list any:', (act.dev_pct < 0).sum(), 'gap', round((act.list_price - act.prix_annuel_ht)[act.dev_pct < 0].sum(),0))
print('\nPrice stats by formule active:')
print(act.groupby('formule').agg(n=('contrat_id','size'), mean_prix=('prix_annuel_ht','mean'), mean_list=('list_price','mean'), mean_dev=('dev_pct','mean'), min_dev=('dev_pct','min'), max_dev=('dev_pct','max')).round(1).to_string())

print('\n=== PARC counts vs contract nb_equipements ===')
parc['charge_kg_num'] = frnum(parc['charge_kg'])
print('parc equip rows', len(parc), 'with contract_id', parc.contrat_id.notna().sum())
cnt = parc.dropna(subset=['contrat_id']).groupby('contrat_id').size().rename('actual_eq')
eq = cc.merge(cnt, left_on='contrat_id', right_index=True, how='left')
eq['actual_eq'] = eq['actual_eq'].fillna(0).astype(int)
eq['diff'] = eq['actual_eq'] - eq['nb_equipements']
print('Contracts with equipment count mismatch:', (eq['diff'] != 0).sum())
print(eq['diff'].value_counts().sort_index().to_string())
print('Active contract mismatches:', ((eq['statut']=='actif') & (eq['diff']!=0)).sum(), 'eq rows in them', eq.loc[(eq['statut']=='actif') & (eq['diff']!=0),'actual_eq'].sum())
print('\nparc contrat_id values not in contracts:', (~parc.contrat_id.dropna().isin(cc.contrat_id)).sum())
print('parc client_ref / agence crosscheck:')
print(pd.crosstab(parc['agence'], parc['client_ref'].str[:3]))

print('\n=== VISITS CONTRACT COVERAGE IDF ===')
parc_map = parc.set_index('equipement_id')['contrat_id']
ii['eq_contract'] = ii['equipement_id'].map(parc_map)
ii['has_eq_contract'] = ii['eq_contract'].notna()
ii['has_rec_contract'] = ii['contrat_id'].notna()
print(pd.crosstab(ii['type'], ii['has_eq_contract']))
print('\nBy type & contract coverage (eq contract nonnull): invoiced share?')
# invoiced flag
inv_ids = set(fi.loc[fi.intervention_id.notna(), 'intervention_id'])
ii['invoiced'] = ii['intervention_id'].isin(inv_ids)
print(ii[ii.statut=='terminee'].groupby(['type','has_eq_contract'])['invoiced'].agg(['count','mean']).round(3).to_string())
print('\ncontract status of eq contract for visits:')
stat = cc.set_index('contrat_id')['statut']
ii['eq_contract_statut'] = ii['eq_contract'].map(stat)
print(pd.crosstab(ii['type'], ii['eq_contract_statut'], dropna=False))
print('\nVisit contrat_id values in cc?', ii['contrat_id'].dropna().isin(cc.contrat_id).mean())
print('Visit eq_contract values in cc?', ii['eq_contract'].dropna().isin(cc.contrat_id).mean())
print('\nVisits with both recorded contract and equipment contract, equal?', (ii.loc[ii.contrat_id.notna() & ii.eq_contract.notna(), 'contrat_id'] == ii.loc[ii.contrat_id.notna() & ii.eq_contract.notna(), 'eq_contract']).mean())

print('\n=== LYON VISITS CONTRACT COVERAGE ===')
il['date_interv'] = ldate(il['Date interv'])
print('Lyon Matériel sample non-EQ:', il.loc[~il['Matériel'].fillna('').str.startswith('EQ-'), 'Matériel'].head(10).tolist())
print('Lyon Matériel EQ share:', il['Matériel'].fillna('').str.startswith('EQ-').mean())
print('Lyon Matériel values starting EQ found in parc:', il.loc[il['Matériel'].fillna('').str.startswith('EQ-'), 'Matériel'].isin(parc.equipement_id).mean())
il['eq_contract'] = il['Matériel'].map(parc_map)
print('Lyon visits with eq contract:', il['eq_contract'].notna().mean(), 'count', il['eq_contract'].notna().sum())
print(pd.crosstab(il['Type'], il['eq_contract'].notna()))
# client-level contracts
print('\nLyon client refs in contracts?', il['Code client'].isin(cc.client_ref).mean(), 'IDF clients in contracts?', ii['client_ref'].isin(cc.client_ref).mean())
print('parc client refs for Lyon in clients_lyon?', parc.loc[parc.agence=='Vénissieux','client_ref'].isin(rd('crm/clients_lyon_ebp.csv', True)['Code']).mean())

print('\n=== INVOICE MATCH FOR LYON BY TYPE & CONTRACT ===')
inv_l_ids = set(fl.loc[fl.intervention_id.notna(), 'intervention_id'])
il['invoiced'] = il['visit_id'].isin(inv_l_ids)
il['has_eq_contract'] = il['eq_contract'].notna()
print(il[il.Etat=='TERMINEE'].groupby(['Type','has_eq_contract'])['invoiced'].agg(['count','mean']).round(3).to_string())
print('\nLyon invoice nature x linked visit type:')
mm = fl[fl.intervention_id.notna()].merge(il[['visit_id','Type','Résultat','eg']] if 'eg' in il else il[['visit_id','Type','Résultat','eq_contract']], left_on='intervention_id', right_on='visit_id', how='left')
print(pd.crosstab(mm['nature'], mm['Type']))
print('\nLyon invoice linked visit contract status:', mm['eq_contract'].map(stat).value_counts(dropna=False).to_dict())
print('\nLyon invoice count by contrat coverage & nature:')
mm['contract_status'] = mm['eq_contract'].map(stat).fillna('no_equip_contract_or_nonEQ')
print(pd.crosstab(mm['contract_status'], mm['nature'], values=mm['montant_ht'], aggfunc=['count','sum']).round(0).to_string())
