import pandas as pd, numpy as np
from pathlib import Path
pd.set_option('display.width',250); pd.set_option('display.max_columns',80); pd.set_option('display.max_rows',200)
BASE=Path('data')
def rd(p, lyon=False): return pd.read_csv(BASE/p, sep=';' if lyon else ',', encoding='utf-8-sig' if lyon else 'utf-8', low_memory=False)
def ldate(s): return pd.to_datetime(s, dayfirst=True, format='mixed', errors='coerce')

gar = rd('stock/garanties_constructeur.csv')
cat = rd('stock/catalogue_pieces.csv')
pu = rd('interventions/pieces_utilisees.csv')
parc = rd('parc/parc_equipements.csv')
ii = pd.read_pickle('analysis/out/ii_enriched.pkl')
il = pd.read_pickle('analysis/out/il_enriched.pkl')
sal = rd('rh/salaries.csv')

print('=== CATALOGUE FAMILIES ===')
print(cat.groupby('famille').agg(n=('ref','size'), buy=('prix_achat_ht','median'), sell=('prix_vente_ht','median')).round(2).to_string())
print('\nfamille x prefix examples:')
print(cat.assign(prefix=cat.ref.str.extract(r'^([A-Z]+)')[0]).groupby('famille')['ref'].head(3).to_string())
print('unique prefixes:', sorted(cat.ref.str.extract(r'^([A-Z]+)')[0].dropna().unique().tolist()))

print('\n=== EXISTING WARRANTY CLAIMS ===')
print('n', len(gar), 'statut:', gar.statut.value_counts().to_dict())
print('fabricant:', gar.fabricant.value_counts().to_dict())
print('saisi_par:', gar.saisi_par.value_counts().to_dict())
print('claimed total', round(gar.montant_reclame_ht.sum(),2), 'avoirs total', round(gar.avoir_ht.sum(),2))
print(gar.groupby('statut').agg(n=('demande_id','size'), claimed=('montant_reclame_ht','sum'), avoir=('avoir_ht','sum'), mean_claimed=('montant_reclame_ht','mean')).round(2).to_string())
print('\nclaim refs freq:', gar.ref_piece.value_counts().head(20).to_dict())
# merge catalogue & equipment & visit
g = gar.merge(cat[['ref','libelle','famille','marque','prix_achat_ht','prix_vente_ht']], left_on='ref_piece', right_on='ref', how='left')
g = g.merge(parc[['equipement_id','marque','date_mise_en_service','vendu_par_brevane','type']].rename(columns={'marque':'eq_marque'}), on='equipement_id', how='left')
g['date_demande']=pd.to_datetime(g.date_demande, errors='coerce')
# visit date
ii_date = ii.drop_duplicates('intervention_id').set_index('intervention_id')['debut_dt'].dt.normalize()
il_date = il.drop_duplicates('visit_id').set_index('visit_id')['date_dt']
g['visit_date'] = g.intervention_id.map(ii_date).fillna(g.intervention_id.map(il_date))
g['delay_days'] = (g.date_demande - g.visit_date).dt.days
g['install_dt'] = ldate(g.date_mise_en_service)
g['age_months_at_visit'] = (g.visit_date - g.install_dt).dt.days/30.44
print('\nClaims merged: unknown part', g.ref.isna().sum(), 'unknown eq', g.eq_marque.isna().sum(), 'unknown visit date', g.visit_date.isna().sum(), 'install null', g.install_dt.isna().sum())
print('claimed vs buying price+65:')
g['calc_claim'] = g.prix_achat_ht + 65
print(g[['ref_piece','famille','marque','eq_marque','prix_achat_ht','prix_vente_ht','montant_reclame_ht','calc_claim','avoir_ht']].head(20).to_string())
print('diff claimed - buy price:', (g.montant_reclame_ht - g.prix_achat_ht).describe().round(1).to_dict())
print('diff claimed - (buy+65):', (g.montant_reclame_ht - g.calc_claim).describe().round(1).to_dict())
print('\nclaim delay days:', g.delay_days.describe(percentiles=[.5,.9]).round(1).to_dict(), 'negative', (g.delay_days<0).sum(), '>60', (g.delay_days>60).sum())
print('\nage months at visit:', g.age_months_at_visit.describe(percentiles=[.5,.9,.95]).round(1).to_dict())
print('claims by statut x age<=24:', pd.crosstab(g.statut, g.age_months_at_visit<=24))
print('\nclaims famille:', g.famille.value_counts().to_dict())
print('claims eq_marque vs fabricant mismatch:', (g.eq_marque != g.fabricant).sum(), 'of', g.eq_marque.notna().sum())
print('claims vendu_par_brevane:', g.vendu_par_brevane.value_counts().to_dict())
print('claims delay by statut:\n', g.groupby('statut')['delay_days'].agg(['count','median','max']).round(1).to_string())
print('claims amount by manufacturer:\n', g.groupby('fabricant').agg(n=('demande_id','size'), claimed=('montant_reclame_ht','sum'), avoir=('avoir_ht','sum'), delay=('delay_days','median')).round(1).to_string())
print('\nrefused out-of-delay details:')
print(g[g.statut.str.contains('refus', na=False)][['demande_id','intervention_id','fabricant','ref_piece','famille','montant_reclame_ht','date_demande','visit_date','delay_days','age_months_at_visit']].head(30).to_string())

# Count claims linked to parts used same visit same ref
pu2 = pu.copy()
g2 = g.merge(pu2[['intervention_id','ref_piece','quantite']], on=['intervention_id','ref_piece'], how='left', indicator=True)
print('\nclaims whose ref_piece appears in pieces_utilisees for visit:', (g2._merge=='both').sum(), 'of', len(g2))

print('\n=== ELIGIBLE UNCLAIMED WARRANTY EVENTS ===')
# build all part usage events with visit/equipment info
pu_i = pu[pu.intervention_id.str.startswith('INT-IDF')].merge(ii[['intervention_id','debut_dt','equipement_id']], on='intervention_id', how='left')
pu_i['date']=pu_i.debut_dt.dt.normalize(); pu_i['branch']='IDF'
pu_l = pu[~pu.intervention_id.str.startswith('INT-IDF')].merge(il[['visit_id','date_dt','Matériel']], left_on='intervention_id', right_on='visit_id', how='left')
pu_l['equipement_id']=pu_l['Matériel']; pu_l['date']=pu_l.date_dt; pu_l['branch']='Lyon'
alle = pd.concat([pu_i[['intervention_id','ref_piece','quantite','date','equipement_id','branch']], pu_l[['intervention_id','ref_piece','quantite','date','equipement_id','branch']]], ignore_index=True)
alle = alle.merge(cat[['ref','libelle','famille','marque','prix_achat_ht']], left_on='ref_piece', right_on='ref', how='left')
alle = alle.merge(parc[['equipement_id','marque','date_mise_en_service','vendu_par_brevane']].rename(columns={'marque':'eq_marque'}), on='equipement_id', how='left')
alle['install_dt']=pd.to_datetime(alle.date_mise_en_service, errors='coerce', format='mixed')
alle['age_months']=(alle.date - alle.install_dt).dt.days/30.44
# warranties by manufacturer
warr_months = {'Polarys':24,'Glacéo':24,'Vulcane':24,'Frigonord':12,'Thermaline':12,'Inoxa':12,'Kalda':12}
alle['warr_months']=alle.eq_marque.map(warr_months)
# check eq_marque present
print('events total', len(alle), 'with eq id', alle.equipement_id.notna().sum(), 'eq known', alle.eq_marque.notna().sum(), 'install known', alle.install_dt.notna().sum())
# existing claim keys
claim_keys = set(g.intervention_id + '|' + g.ref_piece)
alle['claimed'] = (alle.intervention_id + '|' + alle.ref_piece).isin(claim_keys)
# consumables
consumable_fams = cat.loc[cat.famille.isin([])] # placeholder
print('families of used parts:\n', alle.famille.value_counts().to_string())
print('\nfamille vs marque matrix:\n', pd.crosstab(alle.famille, alle.eq_marque).to_string())
# Check which families existing claims cover
print('\nexisting claims by famille:', g.famille.value_counts().to_string())
# Determine exclusion list from memo + claims evidence: use families existing claims include
print('\nparts used with unknown catalogue:', alle.ref.isna().sum())
print('events within warranty period:', ((alle.age_months>=0) & (alle.age_months<=alle.warr_months)).sum())
alle['within_warranty'] = (alle.age_months>=0) & (alle.age_months<=alle.warr_months)
print('within warranty by famille:\n', alle[alle.within_warranty].famille.value_counts().to_string())
print('\nwithin warranty by eq_marque:\n', alle[alle.within_warranty].eq_marque.value_counts().to_string())
print('\nclaimed events within warranty:', alle[alle.within_warranty & alle.claimed].shape[0])
print('claimed events outside warranty:', alle[alle.claimed & ~alle.within_warranty].shape[0])
print('claimed events with unknown eq/warranty:', alle[alle.claimed & (alle.eq_marque.isna() | alle.warr_months.isna() | alle.install_dt.isna())].shape[0])
print('\nexisting claims details with eligibility flags:')
gg = g.merge(alle[['intervention_id','ref_piece','within_warranty','age_months','warr_months']], on=['intervention_id','ref_piece'], how='left')
print(gg[['demande_id','fabricant','famille','statut','montant_reclame_ht','age_months_at_visit','warr_months','within_warranty']].head(30).to_string())
print('existing claims within warranty flag:', gg.within_warranty.value_counts(dropna=False).to_dict())
print('existing claims families:', gg.famille.value_counts().to_dict())
