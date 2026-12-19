import pandas as pd, numpy as np
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 80); pd.set_option('display.max_rows', 150)
def rd(p, lyon=False):
    return pd.read_csv('data/' + p, sep=';' if lyon else ',', encoding='utf-8-sig' if lyon else 'utf-8', low_memory=False)

# 1. Aircall notes classification
a = pd.read_csv('data/telephonie/appels_aircall.csv', low_memory=False)
a['dt'] = pd.to_datetime(a['date_heure'], errors='coerce'); a['missed'] = a.decroche.eq('non')
notes = a['note'].fillna('').str.lower()
cats = {
 'suivi_en_cours': r"quand passe|o. en est|attend pi|relance|pas de date|en retard|suivi|report|report. tech",
 'nouvelle_panne': r"nvl panne|nouvelle panne|panne|ne d.marre|ne refroidit|ne chauffe|fuite|bruit|disjoncte",
 'mecontentement': r"m.content|plainte|col.re|insatisfait|scandale",
 'facture_paiement': r"facture|paiement|r.glement|avoir|impay|relance",
 'devis': r"devis",
 'contrat': r"contrat|renouvellement",
 'attestation_fluides': r"attestation|fluide|tanch.it",
 'piece': r"pi.ce|pièce",
 'rappel': r"rappeler|rappelle",
 'info_divers': r"demande d'info|info|question|horaire|adresse|parking",
}
for k, pat in cats.items():
    a[k] = notes.str.contains(pat, regex=True)
print('=== AIRCALL NOTES CLASSIFICATION ===')
print('calls with a note:', (notes != '').sum(), 'of', len(a), 'share', round((notes != '').mean(), 3))
print('categories among all calls:'); print(a[list(cats)].sum().sort_values(ascending=False).to_string())
print('\ncategories among answered calls with note:')
ans_n = a[(~a.missed) & (notes != '')]
print((ans_n[list(cats)].mean() * 100).round(1).sort_values(ascending=False).to_string())
print('answered calls with note:', len(ans_n), 'answered total:', (~a.missed).sum())
print('total answered talk hours:', round(a.loc[~a.missed, 'duree_s'].sum() / 3600, 0))
print('total wait hours all calls:', round(a['attente_s'].sum() / 3600, 0), 'missed wait hours:', round(a.loc[a.missed, 'attente_s'].sum() / 3600, 0))
print('missed calls client_ref known share:', round(a.loc[a.missed, 'client_ref'].notna().mean(), 3))
print('missed calls by queue:', a[a.missed].file.value_counts().to_dict())
print('missed calls by hour 8-9 vs 18-20:', a[a.missed].dt.dt.hour.isin([8, 9]).sum(), a[a.missed].dt.dt.hour.isin([18, 19, 20]).sum())
print('Monday 8-10 missed count:', a[a.missed & (a.dt.dt.day_name() == 'Monday') & a.dt.dt.hour.isin([8, 9])].shape[0], 'total Monday 8-10', a[(a.dt.dt.day_name() == 'Monday') & a.dt.dt.hour.isin([8, 9])].shape[0])

# 2. Average intervention invoice value (to size missed calls)
allinv = pd.read_pickle('analysis/out/allinv.pkl')
iv = allinv[allinv.nature == 'intervention']
print('\n=== INVOICE VALUE BENCHMARK ===')
print('intervention invoices: n', len(iv), 'mean HT', round(iv.montant_ht.mean(), 1), 'median HT', round(iv.montant_ht.median(), 1))
print('IDF intervention mean', round(iv[iv.branch == 'IDF'].montant_ht.mean(), 1), 'Lyon mean', round(iv[iv.branch == 'Lyon'].montant_ht.mean(), 1))
print('mean TTC', round((iv.montant_ht * 1.2).mean(), 1))

# 3. Lyon overbilling by year
il = pd.read_pickle('analysis/out/il_enriched.pkl').drop_duplicates('visit_id')
cc = rd('contrats/contrats_maintenance.csv'); cform = cc.set_index('contrat_id')['formule']
il['formule_eff'] = il['cov_formule']
eq = il[(il.Etat == 'TERMINEE') & il.covered & il.Type.isin(['DEP', 'RETOUR'])].copy()
eq['bill_parts'] = np.where(eq['formule_eff'].isin(['Essentiel', 'Confort']), eq['part_val'].fillna(0), 0)
eq['bill_labor'] = np.where((eq['formule_eff'] == 'Essentiel') & (eq['Type'] == 'DEP'), 86 * np.maximum(1, np.ceil(eq['duree_min'].fillna(0).clip(lower=0) / 30) / 2), 0)
eq['expected'] = eq['bill_parts'] + eq['bill_labor']
eqi = eq[eq.facture_ht.notna()].copy(); eqi['gap'] = eqi.facture_ht - eqi.expected
eqi['year'] = eqi.date_dt.dt.year
print('\n=== LYON EQ-CONTRACT OVERBILLING BY YEAR ===')
print(eqi.groupby('year').agg(n=('visit_id', 'size'), billed=('facture_ht', 'sum'), expected=('expected', 'sum'), gap=('gap', 'sum'), over_n=('gap', lambda s: (s > 1).sum())).round(0).to_string())
print('gap last 12m (visits Dec25-Nov26):', round(eqi.loc[eqi.date_dt >= '2025-12-01', 'gap'].sum(), 0))
print('by formule x year gap:')
print(eqi.pivot_table(index='formule_eff', columns='year', values='gap', aggfunc='sum', fill_value=0).round(0).to_string())
# missing invoices expected by year
no = eq[eq.facture_ht.isna() & (eq.expected > 0)].copy(); no['year'] = no.date_dt.dt.year
print('missing contract billable by year:', no.groupby('year').agg(n=('visit_id', 'size'), exp=('expected', 'sum')).round(0).to_dict('index'))

# 4. F-gas unknown data and rates
parc = pd.read_pickle('analysis/out/parc_fgas.pkl')
print('\n=== F-GAS DATA GAPS ===')
print('fluid missing by agence (share):', parc.groupby('agence')['fluide'].apply(lambda s: round(s.isna().mean(), 3)).to_dict())
print('charge missing by agence (share):', parc.groupby('agence')['charge'].apply(lambda s: round(s.isna().mean(), 3)).to_dict())
print('both known by agence:', parc.groupby('agence').apply(lambda d: round((d.charge.notna() & d.fluide.notna()).mean(), 3)).to_dict())
print('charge missing count by agence:', parc.groupby('agence')['charge'].apply(lambda s: int(s.isna().sum())).to_dict())
print('fluid missing count by agence:', parc.groupby('agence')['fluide'].apply(lambda s: int(s.isna().sum())).to_dict())
print('noncompliant contracted by formule:')
ccmap = cc.set_index('contrat_id')['formule']
pc = parc[parc.contrat_id.notna()].copy(); pc['formule'] = pc.contrat_id.map(ccmap)
print(pc[pc.oblig.notna()].groupby(['agence', 'formule']).agg(oblig=('oblig', 'size'), noncompliant=('noncompliant', 'sum')).to_string())
print('out-of-contract catch-up by agence:', parc[parc.oblig.notna() & parc.contrat_id.isna() & parc.noncompliant].groupby('agence').size().to_dict())

# 5. IDF stock kit exact numbers
sv = rd('stock/stock_vehicules.csv')
kit_doc = """SONDE-UNI-100 SONDE-UNI-107 SONDE-UNI-114 THERM-UNI-100 THERM-UNI-107 THERM-UNI-114 JOINT-UNI-100 JOINT-UNI-107 JOINT-UNI-114 FILTR-UNI-100 FILTR-UNI-107 FILTR-UNI-114 FLUID-UNI-100 FLUID-UNI-107 FLUID-UNI-114 CONTA-UNI-100 CONTA-UNI-107 CONTA-UNI-114 CONDO-UNI-100 CONDO-UNI-107 CONDO-UNI-114 CHARN-UNI-100 CHARN-UNI-107 CHARN-UNI-114 VEVAP-FRI-100 VEVAP-FRI-107 VEVAP-INO-100 VEVAP-INO-107 RESIS-FRI-100 RESIS-FRI-107 RESIS-INO-100 RESIS-INO-107 DETEN-FRI-100 DETEN-FRI-107 DETEN-INO-100 DETEN-INO-107""".split()
svk = sv[sv.ref.isin(kit_doc)]
print('\n=== VAN KIT ===')
print('lines in kit:', len(svk), 'of', len(sv), 'techs', sv.technicien.nunique())
print('avg actual qty on kit lines:', round(svk.quantite.mean(), 2), 'avg target:', round(svk.quantite_cible_kit.mean(), 2))
print('zero lines kit:', (svk.quantite == 0).sum(), 'share', round((svk.quantite == 0).mean(), 3))
print('below target lines:', (svk.quantite < svk.quantite_cible_kit).sum(), 'share', round((svk.quantite < svk.quantite_cible_kit).mean(), 3))
print('techs with >=1 zero kit line:', svk.assign(z=svk.quantite == 0).groupby('technicien')['z'].any().sum(), 'of', svk.technicien.nunique())
print('qty value of kits at buy price:')
cat = rd('stock/catalogue_pieces.csv')
svk2 = svk.merge(cat[['ref', 'prix_achat_ht', 'prix_vente_ht']], on='ref', how='left')
print('stock value on vans at buy price:', round((svk2.quantite * svk2.prix_achat_ht).sum(), 0), 'target value:', round((svk2.quantite_cible_kit * svk2.prix_achat_ht).sum(), 0))
print('refs in kit doc with cible=0 somewhere:', svk.groupby('ref')['quantite_cible_kit'].max().value_counts().to_dict())
print('techs all lines rows per tech:', sv.groupby('technicien').size().describe().round(1).to_dict())

# 6. Warranty missed last-12 and data gap
gar = rd('stock/garanties_constructeur.csv')
print('\nWarranty: claims filed 2026 to 2026-12-01:', (pd.to_datetime(gar.date_demande) >= '2026-01-01').sum())
pu = rd('interventions/pieces_utilisees.csv')
print('pieces used rows:', len(pu), 'distinct visits:', pu.intervention_id.nunique(), 'share of visits with parts: IDF', round(pu[pu.intervention_id.str.startswith('INT-IDF')].intervention_id.nunique() / 40951 * 100, 1), '% Lyon', round(pu[~pu.intervention_id.str.startswith('INT-IDF')].intervention_id.nunique() / 12942 * 100, 1), '%')

# 7. IDF invoicing delay update with dedupe + app vs papier median and >42 share
ii = pd.read_pickle('analysis/out/ii_enriched.pkl').drop_duplicates('intervention_id')
iv2 = ii[ii.facture_ht.notna() & ii.facture_date.notna()].copy()
iv2['delay'] = (iv2.facture_date - iv2.debut_dt.dt.normalize()).dt.days
print('\n=== IDF INVOICING DELAY dedup ===')
print(iv2.groupby('rapport')['delay'].agg(['count', 'median', 'mean', lambda s: round((s > 42).mean(), 3)]).round(1).to_string())
print('overall IDF delay median/mean:', iv2.delay.median(), round(iv2.delay.mean(), 1), '>42 days n', (iv2.delay > 42).sum())
il2 = il[il.facture_ht.notna() & il.facture_date.notna()].copy()
il2['delay'] = (il2.facture_date - il2.date_dt).dt.days
il2['saisi_delay'] = (il2.saisi_dt - il2.date_dt).dt.days
il2['delay_after_saisi'] = (il2.facture_date - il2.saisi_dt).dt.days
print('Lyon delay invoice-visit:', il2.delay.describe(percentiles=[.5, .9]).round(1).to_dict(), '>42d', (il2.delay > 42).sum(), round(il2.loc[il2.delay > 42, 'facture_ht'].sum(), 0))
print('Lyon saisi-visit median:', il2.saisi_delay.median(), 'invoice after saisi median:', il2.delay_after_saisi.median())
print('Lyon delay by year:', il2.groupby(il2.date_dt.dt.year).delay.agg(['count', 'median', 'mean']).round(1).to_dict('index'))
# invoices raised >42 days after visit as share of visit-linked invoices
print('Lyon share invoices >42d:', round((il2.delay > 42).mean(), 3))
