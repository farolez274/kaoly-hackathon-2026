import pandas as pd, numpy as np
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 80); pd.set_option('display.max_rows', 120)

def rd(p, lyon=False):
    return pd.read_csv('data/' + p, sep=';' if lyon else ',', encoding='utf-8-sig' if lyon else 'utf-8', low_memory=False)
def frnum(s):
    return pd.to_numeric(pd.Series(s).astype(str).str.replace('\u00a0', '', regex=False).str.replace(' ', '', regex=False).str.replace(',', '.', regex=False), errors='coerce')

parc = rd('parc/parc_equipements.csv')
cc = rd('contrats/contrats_maintenance.csv')
ii = pd.read_pickle('analysis/out/ii_enriched.pkl')
il = pd.read_pickle('analysis/out/il_enriched.pkl')

print('dernier_controle_etancheite sample:', parc['dernier_controle_etancheite'].dropna().astype(str).head(10).tolist())
print('null last check:', parc['dernier_controle_etancheite'].isna().sum(), 'of', len(parc))
parc['charge'] = frnum(parc['charge_kg'])
parc['last_check'] = pd.to_datetime(parc['dernier_controle_etancheite'], errors='coerce', format='mixed')
print('last_check parsed range:', parc['last_check'].min(), parc['last_check'].max(), 'nulls after parse', parc['last_check'].isna().sum())
print('fluide values:', parc['fluide'].value_counts(dropna=False).to_dict())
print('charge parsed describe:', parc['charge'].describe(percentiles=[.5, .9, .99]).round(2).to_dict(), 'nulls', parc['charge'].isna().sum())
GWP = {'R404A': 3922, 'R134a': 1430, 'R452A': 2140, 'R449A': 1397, 'R290': 3, 'R744': 1}
parc['gwp'] = parc['fluide'].map(GWP)
print('unknown fluid -> gwp null:', parc.loc[parc.gwp.isna(), 'fluide'].value_counts(dropna=False).to_dict())
parc['tco2'] = parc['charge'] * parc['gwp'] / 1000
parc['oblig'] = np.where(parc['tco2'] > 50, 6, np.where(parc['tco2'] > 5, 12, np.nan))
print('\nEquip with charge known & gwp known:', parc['tco2'].notna().sum(), 'of', len(parc))
print('obligation buckets:', parc['oblig'].value_counts(dropna=False).to_dict())
print('obligation by agence:\n', pd.crosstab(parc['agence'], parc['oblig'].fillna('none_or_unknown')))
print('\ncharge missing by agence:', parc.groupby('agence')['charge'].apply(lambda s: round(s.isna().mean(), 3)).to_dict())
print('last_check missing by agence:', parc.groupby('agence')['last_check'].apply(lambda s: round(s.isna().mean(), 3)).to_dict())
print('charge missing among contract-linked by agence:', parc.assign(has_ct=parc.contrat_id.notna()).groupby(['agence', 'has_ct'])['charge'].apply(lambda s: round(s.isna().mean(), 3)).to_dict())
print('equipment total by agence:', parc['agence'].value_counts().to_dict(), 'with contract:', parc['contrat_id'].notna().groupby(parc['agence']).sum().to_dict())

asof = pd.Timestamp('2026-12-01')
parc['due_date'] = parc.apply(lambda r: (r['last_check'] + pd.DateOffset(months=int(r['oblig']))) if pd.notna(r['oblig']) and pd.notna(r['last_check']) else pd.NaT, axis=1)
parc['overdue'] = parc['due_date'].notna() & (parc['due_date'] < asof)
parc['never_checked'] = parc['oblig'].notna() & parc['last_check'].isna()
parc['noncompliant'] = parc['overdue'] | parc['never_checked']
has_contract = parc['contrat_id'].notna()
print('\n=== F-GAS AS OF 2026-12-01 ===')
print('obligated:', parc['oblig'].notna().sum(), 'by agence:', parc.loc[parc.oblig.notna(), 'agence'].value_counts().to_dict())
print('overdue (checked but expired):', parc['overdue'].sum(), 'never checked:', parc['never_checked'].sum(), 'noncompliant total:', parc['noncompliant'].sum())
print('by agence:\n', parc[parc.oblig.notna()].groupby('agence').agg(oblig=('oblig', 'size'), overdue=('overdue', 'sum'), never=('never_checked', 'sum'), noncompliant=('noncompliant', 'sum'), with_contract=('contrat_id', lambda x: x.notna().sum())).to_string())
print('noncompliant among contracted vs out-of-contract:\n', pd.crosstab(parc.loc[parc.oblig.notna(), 'agence'], [has_contract[parc.oblig.notna()], parc.loc[parc.oblig.notna(), 'noncompliant']]))
# revenue opportunity out-of-contract (noncompliant or all not-checked) at rate card
oc = parc[parc.oblig.notna() & (~has_contract)]
rate = {'Gennevilliers': 145, 'Vénissieux': 135}
oc_nc = oc[oc['noncompliant']]
print('\nout-of-contract obligated equipment:', len(oc), 'noncompliant:', len(oc_nc), 'potential one-off inspection revenue:', round(sum(rate.get(a, 0) for a in oc_nc['agence']), 0))
print('out-of-contract overdue/never by agence:', oc_nc.groupby('agence').size().to_dict(), 'rate card per agence', rate)
print('overdue >90 days by agence:', parc[parc.overdue].assign(days=(asof - parc.loc[parc.overdue, 'due_date']).dt.days).groupby('agence')['days'].agg(['count', 'median', 'max']).round(0).to_string())
# contract customers with noncompliant equipment = service commitment risk
print('\nContracted equipment noncompliant:', (parc.oblig.notna() & has_contract & parc.noncompliant).sum(),
      'by agence:', parc.loc[parc.oblig.notna() & has_contract & parc.noncompliant, 'agence'].value_counts().to_dict())
print('Contracted equipment total with obligation:', (parc.oblig.notna() & has_contract).sum())
# compliance rate among contracted known
print('Contracted compliance rate:', round(1 - (parc.oblig.notna() & has_contract & parc.noncompliant).sum() / max(1, (parc.oblig.notna() & has_contract).sum()), 3))
# Realized leak-control revenue history from invoices linked visits
fi = rd('finance/factures_idf_sage.csv')
print('\nIDF invoices linked to controle_etancheite visits:')
ce_i = ii[(ii.type == 'controle_etancheite')]
print('visits', len(ce_i), 'invoiced', ce_i.facture_ht.notna().sum(), 'billed', round(ce_i.facture_ht.sum(), 0), 'median invoice', ce_i.facture_ht.median(), 'total invoice count 145ish:', (ce_i.facture_ht.round(0) == 145).sum())
print('Lyon CTRL FLUIDE visits:', (il.Type == 'CTRL FLUIDE').sum(), 'invoiced', il.loc[il.Type == 'CTRL FLUIDE', 'facture_ht'].notna().sum(), 'billed', round(il.loc[il.Type == 'CTRL FLUIDE', 'facture_ht'].sum(), 0))
# how many obligated equip actually had an inspection visit in last 12/6 months? via interventions linked to equip
print('\n=== Check visits history for obligated equipment (last 13 months) ===')
ii_u = ii.drop_duplicates('intervention_id')
ce = ii_u[(ii_u.type == 'controle_etancheite') & (ii_u.debut_dt >= '2025-11-01')].groupby('equipement_id')['debut_dt'].max()
parc['last_ce_visit'] = parc['equipement_id'].map(ce)
print('obligated equip with controle_etancheite visit since 2025-11-01:', parc.loc[parc.oblig.notna(), 'last_ce_visit'].notna().sum(), 'of', parc['oblig'].notna().sum())
print('by agence:', parc[parc.oblig.notna()].assign(had_visit=parc.loc[parc.oblig.notna(), 'last_ce_visit'].notna()).groupby('agence')['had_visit'].mean().round(3).to_dict())
# potential revenue for contracted but noncompliant: inspections included in contract (no revenue) but churn risk. out-of-contract count by overdue days
print('\nTop out-of-contract overdue equipment sample:')
print(oc_nc[['equipement_id', 'client_ref', 'agence', 'type', 'marque', 'fluide', 'charge', 'tco2', 'oblig', 'last_check']].head(15).to_string())
# value: if every out-of-contract obligated machine got an inspection in 2027
oneoff = round(sum(rate.get(a, 0) for a in oc_nc['agence']), 0)
recurring = round(sum(rate.get(a, 0) for a in oc['agence']) / 2, 0)  # rough annualised half of base if 12m cycle, 6m doubles
print('\nOne-off catch-up value:', oneoff, '; annualized recurring (assume ~1/yr avg):', recurring)
parc.to_pickle('analysis/out/parc_fgas.pkl')
