import pandas as pd, numpy as np, re
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 80); pd.set_option('display.max_rows', 150)
def rd(p, lyon=False):
    return pd.read_csv('data/' + p, sep=';' if lyon else ',', encoding='utf-8-sig' if lyon else 'utf-8', low_memory=False)
def frnum(s):
    return pd.to_numeric(pd.Series(s).astype(str).str.replace('\u00a0', '', regex=False).str.replace(' ', '', regex=False).str.replace(',', '.', regex=False), errors='coerce')
def band_mid(s):
    t = str(s).replace('\u202f', '').replace(' ', '').replace('€', '').replace('\u20ac', '')
    if t.startswith('>'):
        return 130.0
    if t.startswith('<'):
        return 22.0
    m = re.findall(r'(\d+)-(\d+)', t)
    if m:
        a, b = map(float, m[0]); return (a + b) / 2
    m = re.findall(r'(\d+)', t)
    return float(m[0]) if m else np.nan

ii = pd.read_pickle('analysis/out/ii_enriched.pkl').drop_duplicates('intervention_id').copy()
il = pd.read_pickle('analysis/out/il_enriched.pkl').drop_duplicates('visit_id').copy()
print('dedup shapes', ii.shape, il.shape)
print('ii statut:', ii.statut.value_counts().to_dict())
print('il Etat:', il.Etat.value_counts().to_dict())

# --- IDF unbilled rerun with covered2 ---
ii['covered2'] = ii['covered'] | ii['contrat_id'].notna()
cc = rd('contrats/contrats_maintenance.csv')
cform = cc.set_index('contrat_id')['formule']
ii['formule_eff'] = ii['cov_formule'].fillna(ii['contrat_id'].map(cform))
# parts lookup (ii enriched has val_vente? check)
ii = ii.loc[:, ~ii.columns.duplicated()]
print('has val_vente:', 'val_vente' in ii.columns, [c for c in ii.columns if 'val' in c or 'part' in c])
if 'part_val' in ii.columns:
    ii['part_val'] = pd.to_numeric(ii['part_val'], errors='coerce').fillna(0)
else:
    ii['part_val'] = pd.to_numeric(ii['val_vente'], errors='coerce').fillna(0)
il = il.drop(columns=[c for c in ['val_vente', 'val_achat'] if c in il.columns])
pu = rd('interventions/pieces_utilisees.csv'); cat = rd('stock/catalogue_pieces.csv')
pu = pu.merge(cat[['ref', 'prix_vente_ht', 'prix_achat_ht']], left_on='ref_piece', right_on='ref', how='left')
pu['val_vente'] = pu.quantite * pu.prix_vente_ht; pu['val_achat'] = pu.quantite * pu.prix_achat_ht
parts = pu.groupby('intervention_id')[['val_vente', 'val_achat']].sum().reset_index()
il = il.merge(parts, left_on='visit_id', right_on='intervention_id', how='left', suffixes=('', '_p'))
if 'val_vente' not in il.columns:
    il['val_vente'] = il['val_vente_p'] if 'val_vente_p' in il.columns else np.nan
il['part_val'] = pd.to_numeric(il['val_vente'], errors='coerce').fillna(0)

lab_i = 92 * np.maximum(1, np.ceil(ii['duree_sur_site_min'].fillna(0).clip(lower=0) / 30) / 2)
ii['exp_oc'] = np.where(ii['statut'] != 'terminee', 0,
              np.where(ii['type'].isin(['depannage', 'revisite']),
                       np.where(ii['type'] == 'depannage', 79, 0) + lab_i + ii['part_val'].fillna(0),
                       np.where(ii['type'] == 'controle_etancheite', 145, 0)))
ii['year'] = ii['debut_dt'].dt.year
unb = ii[(ii.statut == 'terminee') & (ii.facture_ht.isna()) & (~ii.covered2) & (ii.type.isin(['depannage', 'revisite', 'controle_etancheite']))].copy()
print('\nIDF unbilled out-of-contract n', len(unb), 'value', round(unb.exp_oc.sum(), 0))
print('by year/months:', unb.groupby(unb.debut_dt.dt.strftime('%Y-%m')).size().tail(6).to_dict())
last12 = unb[unb.debut_dt >= '2025-12-01']
print('IDF unbilled last 12m n', len(last12), 'value', round(last12.exp_oc.sum(), 0))
prev = unb[unb.debut_dt < '2025-12-01']
print('IDF unbilled prior 12m n', len(prev), 'value', round(prev.exp_oc.sum(), 0))
# client absent out of contract
ca = ii[(ii.statut == 'client_absent') & (~ii.covered2) & (ii.facture_ht.isna())]
print('IDF client_absent out-of-contract AND uninvoiced n', len(ca), 'potential travel fees', len(ca) * 79)
print('IDF client_absent out-of-contract total n', ((ii.statut == 'client_absent') & (~ii.covered2)).sum())
# contract-billable missing invoice
cov_fin = ii[(ii.statut == 'terminee') & (ii.covered2) & (ii.type.isin(['depannage', 'revisite']))].copy()
cov_fin['billable_parts'] = np.where(cov_fin['formule_eff'].isin(['Essentiel', 'Confort']), cov_fin['part_val'].fillna(0), 0)
cov_fin['billable_labor'] = np.where((cov_fin['formule_eff'] == 'Essentiel') & (cov_fin['type'] == 'depannage'), 92 * np.maximum(1, np.ceil(cov_fin['duree_sur_site_min'].clip(lower=0) / 30) / 2), 0)
cov_fin['bill_exp'] = cov_fin['billable_parts'] + cov_fin['billable_labor']
ci_no = cov_fin[(cov_fin.facture_ht.isna()) & (cov_fin.bill_exp > 0)]
print('IDF covered no invoice billable n', len(ci_no), 'value', round(ci_no.bill_exp.sum(), 0), 'last12 value', round(ci_no[ci_no.debut_dt >= '2025-12-01'].bill_exp.sum(), 0))
print('IDF TOTAL unbilled 2y:', round(unb.exp_oc.sum() + ci_no.bill_exp.sum() + len(ca) * 79, 0),
      'last12:', round(last12.exp_oc.sum() + ci_no[ci_no.debut_dt >= '2025-12-01'].bill_exp.sum(), 0))

# --- Lyon unbilled ---
il['year'] = il['date_dt'].dt.year
def expected_l(row):
    if row['Etat'] != 'TERMINEE':
        return 0
    if row['Type'] in ['DEP', 'RETOUR']:
        d = row['duree_min'] if pd.notna(row['duree_min']) else 0
        labor = 86 * max(1, np.ceil(max(0, d) / 30) / 2)
        return (69 if row['Type'] == 'DEP' else 0) + labor + (row['part_val'] if pd.notna(row['part_val']) else 0)
    if row['Type'] == 'CTRL FLUIDE':
        return 135
    return 0
il['exp_oc'] = il.apply(expected_l, axis=1)
il['covered_cli_eq'] = il['covered_client_or_eq']
unbl = il[(il.Etat == 'TERMINEE') & (il.facture_ht.isna()) & (~il.covered_cli_eq)].copy()
print('\nLyon unbilled out-of-contract n', len(unbl), 'value', round(unbl.exp_oc.sum(), 0))
print('by type:', unbl.groupby('Type').agg(n=('Type', 'size'), val=('exp_oc', 'sum')).round(0).to_dict('index'))
last12l = unbl[unbl.date_dt >= '2025-12-01']
print('Lyon unbilled last 12m n', len(last12l), 'value', round(last12l.exp_oc.sum(), 0), 'prior 12m', round(unbl[unbl.date_dt < '2025-12-01'].exp_oc.sum(), 0))
ca_l = il[(il.Etat == 'CLIENT ABSENT') & (~il.covered_cli_eq) & (il.facture_ht.isna())]
print('Lyon client_absent out of contract AND uninvoiced n', len(ca_l), 'travel', len(ca_l) * 69)
print('Lyon unbilled excluding Nov-2026: prior 12m', round(unbl[(unbl.date_dt >= '2024-12-01') & (unbl.date_dt < '2025-12-01')].exp_oc.sum(), 0),
      'Dec25-Oct26', round(unbl[(unbl.date_dt >= '2025-12-01') & (unbl.date_dt < '2026-11-01')].exp_oc.sum(), 0))
print('IDF unbilled excluding Nov-2026: Dec25-Oct26', round(unb[(unb.debut_dt >= '2025-12-01') & (unb.debut_dt < '2026-11-01')].exp_oc.sum(), 0))
# Contract-covered missing invoice using equipment-level coverage only
il['formule_eff'] = il['cov_formule'].fillna(il['client_contract_id'].map(cform))
cov_l = il[(il.Etat == 'TERMINEE') & il.covered & il.Type.isin(['DEP', 'RETOUR'])].copy()
cov_l['bill_parts'] = np.where(cov_l['formule_eff'].isin(['Essentiel', 'Confort']), cov_l['part_val'].fillna(0), 0)
cov_l['bill_labor'] = np.where((cov_l['formule_eff'] == 'Essentiel') & (cov_l['Type'] == 'DEP'), 86 * np.maximum(1, np.ceil(cov_l['duree_min'].fillna(0).clip(lower=0) / 30) / 2), 0)
cov_l['bill_exp'] = cov_l['bill_parts'] + cov_l['bill_labor']
cl_no = cov_l[(cov_l.facture_ht.isna()) & (cov_l.bill_exp > 0)]
print('Lyon eq-contract no invoice billable n', len(cl_no), 'value', round(cl_no.bill_exp.sum(), 0), 'last12', round(cl_no[cl_no.date_dt >= '2025-12-01'].bill_exp.sum(), 0))
print('Lyon TOTAL unbilled 2y:', round(unbl.exp_oc.sum() + cl_no.bill_exp.sum(), 0), 'last12:', round(last12l.exp_oc.sum() + cl_no[cl_no.date_dt >= '2025-12-01'].bill_exp.sum(), 0))

# --- Repeats ---
sal = rd('rh/salaries.csv'); sal['cost_mid'] = sal['cout_annuel_charge_tranche'].map(band_mid)
tech = sal[sal.date_sortie.isna() & sal.poste.str.contains('technicien|chef', case=False, na=False)]
hourly = tech.cost_mid.mean() * 1000 / 1607
print('\n=== REPEATS ===')
print('tech active', len(tech), 'avg cost k', round(tech.cost_mid.mean(), 1), 'hourly loaded €', round(hourly, 1))
rev_i = ii[ii.type == 'revisite']; rev_l = il[il.Type == 'RETOUR']
print('IDF revisite n', len(rev_i), 'finished', (rev_i.statut == 'terminee').sum(), 'travel+onsite h finished', round((rev_i.loc[rev_i.statut=='terminee','trajet_min'].sum() + rev_i.loc[rev_i.statut=='terminee','duree_sur_site_min'].sum())/60))
print('Lyon RETOUR n', len(rev_l), 'finished', (rev_l.Etat=='TERMINEE').sum(), 'onsite h finished', round(rev_l.loc[rev_l.Etat=='TERMINEE','duree_min'].sum()/60))
print('IDF revisite finished last12 h:', round((rev_i[(rev_i.statut=='terminee') & (rev_i.debut_dt>='2025-12-01')]['trajet_min'].sum() + rev_i[(rev_i.statut=='terminee') & (rev_i.debut_dt>='2025-12-01')]['duree_sur_site_min'].sum())/60))
print('Lyon RETOUR finished last12 h:', round(rev_l[(rev_l.Etat=='TERMINEE') & (rev_l.date_dt>='2025-12-01')]['duree_min'].sum()/60))
print('avg IDF travel min', round(rev_i.loc[rev_i.statut=='terminee','trajet_min'].mean(), 1))
# revisite origin resultat 72% piece_a_commander
linked = rev_i[rev_i.intervention_origine.notna()]
print('revisites with linked origin:', len(linked), 'share:', round(len(linked)/len(rev_i), 3))
# status counts
print('revisite type of origin: need join')
orig = ii.set_index('intervention_id')[['resultat', 'type', 'technicien', 'debut_dt']]
j = linked.join(orig.add_prefix('o_'), on='intervention_origine')
print('origin resultat:', j.o_resultat.value_counts(normalize=True).round(3).to_dict())
print('same tech:', round((j.technicien == j.o_technicien).mean(), 3))
# split revisites by origin resultat
print('revisite counts by origin resultat:', j.o_resultat.value_counts().to_dict())
# piece a commander overall in IDF
print('IDF piece_a_commander finished depannage+revisite:', (ii[(ii.statut=='terminee') & (ii.type.isin(['depannage','revisite']))].resultat=='piece_a_commander').sum())
print('Lyon piece a commander finished DEP+RETOUR:', (il[(il.Etat=='TERMINEE') & (il.Type.isin(['DEP','RETOUR']))].Résultat=='piece a commander').sum())
print('Lyon resultat distribution DEP+RETOUR finished:', il[(il.Etat=='TERMINEE') & (il.Type.isin(['DEP','RETOUR']))].Résultat.value_counts(normalize=True).round(3).to_dict())
print('IDF resultat distribution finished DEP+REV:', ii[(ii.statut=='terminee') & (ii.type.isin(['depannage','revisite']))].resultat.value_counts(normalize=True).round(3).to_dict())

# --- Contracts ---
print('\n=== CONTRACTS (further) ===')
cc['date_debut'] = pd.to_datetime(cc.date_debut, errors='coerce'); cc['date_fin'] = pd.to_datetime(cc.date_fin, errors='coerce')
cc['list_price'] = cc.formule.map({'Essentiel': 480, 'Confort': 890, 'Premium': 1450}) + cc.formule.map({'Essentiel': 60, 'Confort': 110, 'Premium': 190}) * cc.nb_equipements
act = cc[cc.statut == 'actif'].copy()
print('active contracts:', len(act), 'annual value', round(act.prix_annuel_ht.sum(), 0), 'by formule:', act.groupby('formule')['prix_annuel_ht'].sum().round(0).to_dict())
print('échu non renouvelé:', cc[cc.statut == 'échu non renouvelé'].agg(n=('contrat_id', 'size'), val=('prix_annuel_ht', 'sum')).round(0).to_dict())
print('résilié:', cc[cc.statut == 'résilié'].agg(n=('contrat_id', 'size'), val=('prix_annuel_ht', 'sum')).round(0).to_dict())
print('lost total annual:', round(cc.loc[cc.statut != 'actif', 'prix_annuel_ht'].sum(), 0))
print('échu by reconduction:', pd.crosstab(cc.loc[cc.statut == 'échu non renouvelé', 'reconduction'], cc.loc[cc.statut == 'échu non renouvelé', 'formule']))
print('date_fin range échu:', cc.loc[cc.statut == 'échu non renouvelé', 'date_fin'].min(), cc.loc[cc.statut == 'échu non renouvelé', 'date_fin'].max())
print('échu by year of date_fin:', cc.loc[cc.statut == 'échu non renouvelé', 'date_fin'].dt.year.value_counts().sort_index().to_dict())
print('résilié by year date_fin:', cc.loc[cc.statut == 'résilié', 'date_fin'].dt.year.value_counts().sort_index().to_dict())
print('active expresse n:', (act.reconduction == 'expresse').sum(), 'annual value:', round(act.loc[act.reconduction == 'expresse', 'prix_annuel_ht'].sum(), 0))
print('active expresse with date_fin <= 2027-12-01:', ((act.reconduction == 'expresse') & (act.date_fin <= '2027-12-01')).sum(), 'value', round(act.loc[(act.reconduction == 'expresse') & (act.date_fin <= '2027-12-01'), 'prix_annuel_ht'].sum(), 0))
print('active expresse expiring in next 6 months (<= 2027-06-01):', ((act.reconduction == 'expresse') & (act.date_fin <= '2027-06-01')).sum(), 'value', round(act.loc[(act.reconduction == 'expresse') & (act.date_fin <= '2027-06-01'), 'prix_annuel_ht'].sum(), 0))
print('active date_fin min/max:', act.date_fin.min(), act.date_fin.max(), 'null', act.date_fin.isna().sum())
# contracts with date_fin already passed but still active?
print('active with date_fin < 2026-12-01:', (act.date_fin < '2026-12-01').sum())
print('active expiring by month (next 18m):')
print(act[(act.reconduction == 'expresse')].groupby(act.date_fin.dt.to_period('M')).size().head(24).to_dict())
# discount vs list
act['dev_pct'] = (act.prix_annuel_ht / act.list_price - 1) * 100
print('active below list: n', (act.dev_pct < -0.5).sum(), 'gap to list', round((act.list_price - act.prix_annuel_ht)[act.dev_pct < -0.5].sum(), 0), '>10% below', (act.dev_pct < -10).sum(), round((act.list_price - act.prix_annuel_ht)[act.dev_pct < -10].sum(), 0), 'above list >10%', (act.dev_pct > 10).sum())

# --- P&L branch direct cost ---
print('\n=== BRANCH DIRECT MARGIN (2025/2026 proxy) ===')
allinv = pd.read_pickle('analysis/out/allinv.pkl')
rev = allinv.groupby(['branch', allinv.date_facture.dt.year])['montant_ht'].sum().unstack().round(0)
print('invoice revenue HT by branch/year:\n', rev.to_string())
# parts purchase cost by branch (pieces_utilisees all time and last 12m)
pu2 = pu.copy()
pu2['branch'] = np.where(pu2.intervention_id.str.startswith('INT-IDF'), 'IDF', 'Lyon')
pu2['dt'] = np.where(pu2.intervention_id.str.startswith('INT-IDF'), pu2.intervention_id.map(ii.set_index('intervention_id')['debut_dt']), pu2.intervention_id.map(il.drop_duplicates('visit_id').set_index('visit_id')['date_dt']))
pu2['dt'] = pd.to_datetime(pu2['dt'], errors='coerce')
print('parts purchase cost 2y by branch:', pu2.groupby('branch')['val_achat'].sum().round(0).to_dict())
print('parts purchase cost last12 by branch:', pu2[pu2.dt >= '2025-12-01'].groupby('branch')['val_achat'].sum().round(0).to_dict())
print('parts sold value 2y by branch:', pu2.groupby('branch')['val_vente'].sum().round(0).to_dict())
# payroll by site active
sal['cost_k'] = sal.cost_mid
act_sal = sal[sal.date_sortie.isna()]
print('\nPayroll by site (active, mid-band k€):\n', act_sal.groupby('site')['cost_k'].agg(['count', 'sum']).round(0).to_string())
print('Payroll by site/service:\n', act_sal.pivot_table(index='service', columns='site', values='cost_k', aggfunc='sum', fill_value=0).round(0).to_string())
print('Active FTE by site:', act_sal.groupby('site')['temps_travail_pct'].sum().div(100).round(1).to_dict())
print('Total active payroll est k€ (mid-band):', round(act_sal.cost_k.sum(), 0), 'vs P&L 2026 personnel 7410k (incl temp, charges)')
# 2026 gross margin by branch: revenue - parts purchase (not full COGS which includes equipment)
print('\nDirect margin proxy 2026:')
for b in ['IDF', 'Lyon']:
    r = allinv[(allinv.branch == b) & (allinv.date_facture.dt.year == 2026) & (allinv.date_facture <= '2026-11-30')]['montant_ht'].sum()
    c = pu2[(pu2.branch == b) & (pu2.dt >= '2025-12-01') & (pu2.dt <= '2026-11-30')]['val_achat'].sum()
    print(b, 'TTM-ish 2026 revenue', round(r, 0), 'parts cost last12', round(c, 0), 'ratio parts/rev', round(c / r * 100, 1), '%')
pd.to_pickle({'ii': ii, 'il': il}, 'analysis/out/final_frames.pkl')
