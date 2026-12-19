import pandas as pd
import numpy as np
from pathlib import Path

pd.set_option('display.width', 240)
pd.set_option('display.max_columns', 60)
pd.set_option('display.max_rows', 120)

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
clients_i = rd('crm/clients_idf_sellsy.csv')
clients_l = rd('crm/clients_lyon_ebp.csv', True)

# Normalize Lyon invoice columns
fl = fl.rename(columns={
    'N° pièce': 'numero', 'Date': 'date_facture', 'Code client': 'client_ref', 'Nature': 'nature',
    'Réf. bon': 'intervention_id', 'Total HT': 'montant_ht_s', 'Total TTC': 'montant_ttc_s',
    'Echéance': 'date_echeance', 'Réglée le': 'date_reglement', 'Relances': 'nb_relances'
})
fl['montant_ht'] = frnum(fl['montant_ht_s']).round(2)
fl['montant_ttc'] = frnum(fl['montant_ttc_s']).round(2)
fl['date_facture'] = ldate(fl['date_facture'])
fl['date_echeance'] = ldate(fl['date_echeance'])
fl['date_reglement'] = ldate(fl['date_reglement'])
fl['nature'] = fl['nature'].str.lower()

fi['date_facture'] = pd.to_datetime(fi['date_facture'], errors='coerce')
fi['date_echeance'] = pd.to_datetime(fi['date_echeance'], errors='coerce')
fi['date_reglement'] = pd.to_datetime(fi['date_reglement'], errors='coerce')

print('=== REVENUE BY YEAR & BRANCH (invoice date) ===')
fi['year'] = fi['date_facture'].dt.year
fl['year'] = fl['date_facture'].dt.year
print('IDF by year/nature:')
print(fi.pivot_table(index='year', columns='nature', values='montant_ht', aggfunc=['count', 'sum'], fill_value=0).round(0).to_string())
print('\nLyon by year/nature:')
print(fl.pivot_table(index='year', columns='nature', values='montant_ht', aggfunc=['count', 'sum'], fill_value=0).round(0).to_string())
print('\nTotal HT by branch/year:')
print(fi.groupby('year')['montant_ht'].sum().round(0))
print(fl.groupby('year')['montant_ht'].sum().round(0))
print('2025 total:', round(fi.loc[fi.year == 2025, 'montant_ht'].sum() + fl.loc[fl.year == 2025, 'montant_ht'].sum(), 0))
print('2025 count IDF', (fi.year == 2025).sum(), 'Lyon', (fl.year == 2025).sum())

print('\n=== INVOICE PAYMENT STATUS ===')
for name, df in [('IDF', fi), ('Lyon', fl)]:
    paid = df['date_reglement'].notna()
    print(name, 'invoices', len(df), 'paid', paid.sum(), 'unpaid', (~paid).sum(),
          'unpaid HT', round(df.loc[~paid, 'montant_ht'].sum(), 0),
          'total HT', round(df['montant_ht'].sum(), 0))
    print('year of unpaid:', df.loc[~paid, 'date_facture'].dt.year.value_counts().sort_index().to_dict())
    print('unpaid by nature:', df.loc[~paid].groupby('nature')['montant_ht'].agg(['count', 'sum']).round(0).to_dict('index'))

print('\n=== MATCHING INVOICES TO VISITS ===')
# IDF: invoices with intervention_id
idf_inv_visits = fi['intervention_id'].dropna()
print('IDF intervention invoices:', len(fi[fi['intervention_id'].notna()]), 'unique visit ids:', idf_inv_visits.nunique(),
      'dup visit ids:', idf_inv_visits.duplicated().sum())
ii['debut_dt'] = pd.to_datetime(ii['debut_intervention'], errors='coerce')
print('IDF visits total', len(ii), 'status counts', ii['statut'].value_counts().to_dict())
ii_fin = ii[ii['statut'] == 'terminee'].copy()
ii_fin['invoiced'] = ii_fin['intervention_id'].isin(set(idf_inv_visits))
print('IDF finished visits', len(ii_fin), 'invoiced', ii_fin['invoiced'].sum(), 'not invoiced', (~ii_fin['invoiced']).sum())
print('not invoiced by year/type/resultat/rapport:')
print(ii_fin[~ii_fin['invoiced']].groupby([ii_fin['debut_dt'].dt.year, 'type']).size())
print(ii_fin[~ii_fin['invoiced']]['resultat'].value_counts(dropna=False).to_dict())
print(ii_fin[~ii_fin['invoiced']]['rapport'].value_counts().to_dict())
print('invoiced rate by type:\n', ii_fin.groupby('type')['invoiced'].agg(['count', 'mean']).round(3))
print('invoiced rate by year:\n', ii_fin.groupby(ii_fin['debut_dt'].dt.year)['invoiced'].agg(['count', 'mean']).round(3))
print('invoiced rate by rapport:\n', ii_fin.groupby('rapport')['invoiced'].agg(['count', 'mean']).round(3))

# IDF invoices whose linked intervention doesn't exist
missing_visit = fi[fi['intervention_id'].notna() & ~fi['intervention_id'].isin(set(ii['intervention_id']))]
print('IDF invoices linked to unknown visit:', len(missing_visit), missing_visit['montant_ht'].sum().round(0))

# Lyon invoices vs visits
il['visit_id'] = il['N° bon']
il['date_interv'] = ldate(il['Date interv'])
il['date_saisi'] = ldate(il['Saisi le'])
print('\nLyon visits total', len(il), 'Etat counts', il['Etat'].value_counts().to_dict())
fl_visits = fl['intervention_id'].dropna()
print('Lyon invoices with Réf. bon:', fl['intervention_id'].notna().sum(), 'unique', fl_visits.nunique(), 'dups', fl_visits.duplicated().sum())
il_fin = il[il['Etat'] == 'TERMINEE'].copy()
il_fin['invoiced'] = il_fin['visit_id'].isin(set(fl_visits))
print('Lyon finished visits', len(il_fin), 'invoiced', il_fin['invoiced'].sum(), 'not', (~il_fin['invoiced']).sum())
print(il_fin[~il_fin['invoiced']].groupby([il_fin['date_interv'].dt.year, 'Type']).size())
print('invoiced rate by Type:\n', il_fin.groupby('Type')['invoiced'].agg(['count', 'mean']).round(3))
print(il_fin[~il_fin['invoiced']]['Résultat'].value_counts(dropna=False).to_dict())
print('invoiced rate by Resultat:\n', il_fin.groupby('Résultat')['invoiced'].agg(['count', 'mean']).round(3))
print('Lyon invoices linked to unknown visit:', fl['intervention_id'].notna().sum() - fl['intervention_id'].dropna().isin(set(il['visit_id'])).sum())

print('\n=== INVOICING DELAY ===')
# IDF invoice delay; need date_facture vs visit date
inv_i = fi[fi['intervention_id'].notna()].merge(ii[['intervention_id', 'debut_intervention', 'debut_dt', 'type', 'rapport', 'statut', 'resultat']], on='intervention_id', how='left')
inv_i['delay_days'] = (inv_i['date_facture'] - inv_i['debut_dt'].dt.normalize()).dt.days
print('IDF delay days stats:', inv_i['delay_days'].describe(percentiles=[.5, .75, .9, .95, .99]).round(1).to_dict())
print('IDF delay by rapport:\n', inv_i.groupby('rapport')['delay_days'].describe(percentiles=[.5, .9]).round(1))
print('IDF delay by year:\n', inv_i.groupby(inv_i['date_facture'].dt.year)['delay_days'].median())
print('IDF invoices >42 days after visit:', (inv_i['delay_days'] > 42).sum())

inv_l = fl[fl['intervention_id'].notna()].merge(il[['visit_id', 'date_interv', 'date_saisi', 'Type', 'Résultat']], left_on='intervention_id', right_on='visit_id', how='left')
inv_l['delay_invoice_from_visit'] = (inv_l['date_facture'] - inv_l['date_interv']).dt.days
inv_l['delay_saisi_from_visit'] = (inv_l['date_saisi'] - inv_l['date_interv']).dt.days
inv_l['delay_invoice_from_saisi'] = (inv_l['date_facture'] - inv_l['date_saisi']).dt.days
for c in ['delay_invoice_from_visit', 'delay_saisi_from_visit', 'delay_invoice_from_saisi']:
    print('Lyon', c, inv_l[c].describe(percentiles=[.5, .75, .9, .95, .99]).round(1).to_dict(), 'neg', (inv_l[c] < 0).sum())
print('Lyon invoices >42d after visit:', (inv_l['delay_invoice_from_visit'] > 42).sum(),
      'value HT', round(inv_l.loc[inv_l['delay_invoice_from_visit'] > 42, 'montant_ht'].sum(), 0))
print('Lyon invoices >42d after saisie:', (inv_l['delay_invoice_from_saisi'] > 42).sum(),
      'value HT', round(inv_l.loc[inv_l['delay_invoice_from_saisi'] > 42, 'montant_ht'].sum(), 0))
print('Lyon delays by month/year:')
print(inv_l.groupby(inv_l['date_interv'].dt.to_period('Q'))[['delay_invoice_from_visit', 'delay_saisi_from_visit']].median().round(1).to_string())

print('\n=== INVOICE AMOUNTS DISTRIBUTION ===')
for name, df in [('IDF', fi), ('Lyon', fl)]:
    print(name, df.groupby('nature')['montant_ht'].describe(percentiles=[.1, .5, .9]).round(1).to_string())
