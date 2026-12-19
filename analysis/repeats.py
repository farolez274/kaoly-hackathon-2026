import pandas as pd, numpy as np
from pathlib import Path
pd.set_option('display.width',250); pd.set_option('display.max_columns',80); pd.set_option('display.max_rows',150)
BASE=Path('data')
def rd(p, lyon=False): return pd.read_csv(BASE/p, sep=';' if lyon else ',', encoding='utf-8-sig' if lyon else 'utf-8', low_memory=False)
def frnum(s): return pd.to_numeric(pd.Series(s).astype(str).str.replace('\u00a0','',regex=False).str.replace(' ','',regex=False).str.replace(',','.',regex=False), errors='coerce')
def ldate(s): return pd.to_datetime(s, dayfirst=True, format='mixed', errors='coerce')

ii = pd.read_pickle('analysis/out/ii_enriched.pkl')
il = pd.read_pickle('analysis/out/il_enriched.pkl')
sal = rd('rh/salaries.csv')
sv = rd('stock/stock_vehicules.csv')
sm = rd('stock/stock_magasins.csv')
cat = rd('stock/catalogue_pieces.csv')
pu = rd('interventions/pieces_utilisees.csv')
parc = rd('parc/parc_equipements.csv')
cc = rd('contrats/contrats_maintenance.csv')

print('=== SALARY COST BANDS ===')
print(sal['cout_annuel_charge_tranche'].value_counts().to_string())
print('\nActive (date_sortie null):', sal['date_sortie'].isna().sum())
print('Active by site:', sal['date_sortie'].isna().groupby(sal.site).sum().to_dict())
print('Active by site/service:\n', pd.crosstab(sal.loc[sal.date_sortie.isna(),'site'], sal.loc[sal.date_sortie.isna(),'service']).to_string())
print('\nTechnicians cost bands (poste contains technicien or team leader):')
tech = sal[sal.poste.str.contains('technicien|chef', case=False, na=False)]
print(tech[['matricule','poste','service','site','date_sortie','niveau_technique','cout_annuel_charge_tranche']].groupby(['site','poste','niveau_technique','cout_annuel_charge_tranche'], dropna=False).size().to_string())
print('turnover departures:', sal['date_sortie'].notna().sum(), sal.loc[sal.date_sortie.notna(), ['matricule','prenom','nom','poste','site','date_entree','date_sortie']].to_string())

print('\n=== REPEAT VISITS ===')
print('IDF type counts all:', ii['type'].value_counts().to_dict())
print('IDF finished by type:', ii[ii.statut=='terminee']['type'].value_counts().to_dict())
print('IDF revisite by year:', ii[ii.type=='revisite'].assign(y=ii.loc[ii.type=='revisite','debut_dt'].dt.year).groupby('y').size().to_dict())
print('IDF first-visit breakdown: depannage count', (ii.type=='depannage').sum(), 'revisite', (ii.type=='revisite').sum(), 'ratio', round((ii.type=='revisite').sum()/(ii.type=='depannage').sum()*100,1))
print('IDF resultat depannage (finished):\n', ii[(ii.statut=='terminee')&(ii.type=='depannage')]['resultat'].value_counts(normalize=True).round(3).to_dict())
print('IDF first-time resolution depannage:', round((ii[(ii.statut=='terminee')&(ii.type=='depannage')]['resultat']=='resolu').mean()*100,1),'%')
print('IDF revisite origin recorded:', ii[ii.type=='revisite']['intervention_origine'].notna().mean().round(3), 'n', ii[ii.type=='revisite']['intervention_origine'].notna().sum(), 'of', (ii.type=='revisite').sum())
print('Lyon Type counts:', il['Type'].value_counts().to_dict())
print('Lyon RETOUR/DEP ratio:', round((il.Type=='RETOUR').sum()/(il.Type=='DEP').sum()*100,1), 'RETOUR', (il.Type=='RETOUR').sum(), 'DEP', (il.Type=='DEP').sum())
print('Lyon DEP resultat:', il[il.Type=='DEP']['Résultat'].value_counts(normalize=True).round(3).to_dict())
print('Lyon first-time resolution DEP:', round((il[il.Type=='DEP']['Résultat']=='resolu').mean()*100,1),'%')
print('Lyon by year/types:\n', pd.crosstab(il['date_dt'].dt.year, il['Type']).to_string())
print('IDF by year/types:\n', pd.crosstab(ii['debut_dt'].dt.year, ii['type']).to_string())

# Link IDF revisite to origin (origin IDs may be in ii or another id prefix e.g. DV24? check)
origin_ids = ii.set_index('intervention_id')
rev = ii[ii.type=='revisite'].copy()
rev['origin_exists'] = rev['intervention_origine'].isin(origin_ids.index)
print('\nIDF revisite origin exists:', rev.origin_exists.sum(), 'of', len(rev), 'origin null', rev.intervention_origine.isna().sum())
# origin id prefix
print('origin prefix sample:', rev['intervention_origine'].dropna().str[:6].value_counts().head(10).to_dict())
r2 = rev[rev.origin_exists].copy()
for c in ['type','resultat','statut','priorite','tech' if 'tech' in r2 else 'technicien']:
    pass
# join origin info
oo = origin_ids[['type','resultat','statut','priorite','technicien','debut_dt','duree_sur_site_min','trajet_min','code_panne']].add_prefix('orig_')
r2 = r2.join(oo, on='intervention_origine')
print('Revisite origin type:', r2['orig_type'].value_counts().to_dict())
print('Revisite origin resultat:', r2['orig_resultat'].value_counts().to_dict())
print('Revisite origin statut:', r2['orig_statut'].value_counts().to_dict())
r2['gap_days'] = (r2['debut_dt'].dt.normalize() - r2['orig_debut_dt'].dt.normalize()).dt.days
print('gap days stats:', r2['gap_days'].describe(percentiles=[.25,.5,.75,.9]).round(1).to_dict())
print('same technician revisite:', (r2['technicien']==r2['orig_technicien']).mean().round(3))
print('origin piece_a_commander share among linked revisits:', (r2['orig_resultat']=='piece_a_commander').mean().round(3))
print('revisite resultat:', r2['resultat'].value_counts(normalize=True).round(3).to_dict())

# Repeat visit cost
# technician hourly cost from active technical staff bands midpoint
def band_mid(s):
    import re
    t=str(s).replace('\u202f','').replace(' ','').replace('\u20ac','')
    if t.startswith('>'): return 130.0  # >120k -> 130k
    m=re.findall(r'(\d+)-(\d+)', t)
    if m: a,b=map(float,m[0]); return (a+b)/2
    m=re.findall(r'(\d+)', t)
    if m: return float(m[0])
    return np.nan
sal['cost_mid'] = sal['cout_annuel_charge_tranche'].map(band_mid)
tech_active = sal[sal.date_sortie.isna() & sal.poste.str.contains('technicien|chef', case=False, na=False)]
print('\nTech active count', len(tech_active), 'avg mid cost k€', round(tech_active.cost_mid.mean(),1), 'median', tech_active.cost_mid.median())
# hourly cost assuming 1607 productive hours (35h*46 weeks) or 1820 paid hours; use 1500 productive hours? compute both
avg_cost = tech_active.cost_mid.mean()*1000
hourly = avg_cost/1607
print('avg loaded annual €', round(avg_cost), 'hourly @1607h', round(hourly,1))
rev_idf = ii[(ii.type=='revisite')]
print('\nIDF revisites all:', len(rev_idf), 'travel min sum', rev_idf.trajet_min.sum(), 'onsite sum', rev_idf.duree_sur_site_min.sum(), 'total h', round((rev_idf.trajet_min.sum()+rev_idf.duree_sur_site_min.sum())/60))
print('IDF revisites finished:', len(rev_idf[rev_idf.statut=='terminee']), 'travel min', rev_idf[rev_idf.statut=='terminee'].trajet_min.sum(), 'onsite', rev_idf[rev_idf.statut=='terminee'].duree_sur_site_min.sum(), 'total h', round((rev_idf[rev_idf.statut=='terminee'].trajet_min.sum()+rev_idf[rev_idf.statut=='terminee'].duree_sur_site_min.sum())/60))
rev_l = il[(il.Type=='RETOUR') & (il.Etat=='TERMINEE')]
print('Lyon RETOUR finished:', len(rev_l), 'onsite min sum', rev_l.duree_min.sum(), 'h', round(rev_l.duree_min.sum()/60), 'median dur', rev_l.duree_min.median(), 'travel not logged')
# estimate travel from IDF avg per visit*minutes maybe report separately
avg_idf_travel = rev_idf[rev_idf.statut=='terminee'].trajet_min.mean()
print('avg IDF revisit travel min', round(avg_idf_travel,1))
print('Total repeat hours (onsite+travel IDF; onsite Lyon):', round((rev_idf[rev_idf.statut=='terminee'].trajet_min.sum()+rev_idf[rev_idf.statut=='terminee'].duree_sur_site_min.sum() + rev_l.duree_min.sum())/60))
print('Est cost IDF revisits:', round((rev_idf[rev_idf.statut=='terminee'].trajet_min.sum()+rev_idf[rev_idf.statut=='terminee'].duree_sur_site_min.sum())/60*hourly))
print('Est cost Lyon RETOUR onsite:', round(rev_l.duree_min.sum()/60*hourly), 'with travel est:', round((rev_l.duree_min.sum()+len(rev_l)*avg_idf_travel)/60*hourly))
print('Total repeat cost est (incl Lyon travel est):', round(((rev_idf[rev_idf.statut=='terminee'].trajet_min.sum()+rev_idf[rev_idf.statut=='terminee'].duree_sur_site_min.sum() + rev_l.duree_min.sum()+len(rev_l)*avg_idf_travel)/60)*hourly))

# Van kit analysis
print('\n=== VAN KIT ===')
print('stock_vehicules shape', sv.shape, 'techs', sv.technicien.nunique(), 'refs', sv.ref.nunique(), 'rows per tech', sv.groupby('technicien').size().describe().to_dict())
print('quantite_cible_kit distribution:', sv.quantite_cible_kit.value_counts().to_dict())
print('quantite distribution:', sv.quantite.value_counts().to_dict())
print('first tech rows:\n', sv[sv.technicien==sv.technicien.iloc[0]].head(50).to_string())
print('\nrefs per tech pattern overlap: top refs by occurrence:', sv.ref.value_counts().head(15).to_dict())
print('unique refs with cible>0:', sv.loc[sv.quantite_cible_kit>0,'ref'].nunique())
# kit list from document: 40 refs? check
kit_doc = """SONDE-UNI-100 SONDE-UNI-107 SONDE-UNI-114 THERM-UNI-100 THERM-UNI-107 THERM-UNI-114 JOINT-UNI-100 JOINT-UNI-107 JOINT-UNI-114 FILTR-UNI-100 FILTR-UNI-107 FILTR-UNI-114 FLUID-UNI-100 FLUID-UNI-107 FLUID-UNI-114 CONTA-UNI-100 CONTA-UNI-107 CONTA-UNI-114 CONDO-UNI-100 CONDO-UNI-107 CONDO-UNI-114 CHARN-UNI-100 CHARN-UNI-107 CHARN-UNI-114 VEVAP-FRI-100 VEVAP-FRI-107 VEVAP-INO-100 VEVAP-INO-107 RESIS-FRI-100 RESIS-FRI-107 RESIS-INO-100 RESIS-INO-107 DETEN-FRI-100 DETEN-FRI-107 DETEN-INO-100 DETEN-INO-107""".split()
print('kit doc refs count', len(kit_doc), 'present in sv:', sum(k in set(sv.ref) for k in kit_doc))
print('sv refs not in kit doc share rows:', round((~sv.ref.isin(kit_doc)).mean(),3))
print('non-kit refs sample:', sv.loc[~sv.ref.isin(kit_doc),'ref'].value_counts().head(20).to_dict())
# stockout: quantite==0 vs cible
sv['in_kit']=sv.ref.isin(kit_doc)
print('in_kit rows:', sv.in_kit.sum(), 'of', len(sv), 'avg qty in kit:', round(sv.loc[sv.in_kit,'quantite'].mean(),2), 'avg target:', round(sv.loc[sv.in_kit,'quantite_cible_kit'].mean(),2))
print('zero stock on kit lines:', (sv.loc[sv.in_kit,'quantite']==0).sum(), 'of', sv.in_kit.sum(), round((sv.loc[sv.in_kit,'quantite']==0).mean(),3))

# Usage of parts vs kit
print('\n=== PARTS USAGE vs KIT ===')
print('pieces_utilisees rows', len(pu), 'unique refs', pu.ref_piece.nunique(), 'visit ids', pu.intervention_id.nunique())
print('usage by ref top 25:\n', pu.groupby('ref_piece')['quantite'].sum().sort_values(ascending=False).head(25).to_string())
print('share of part lines whose ref in 2019 kit:', round(pu.ref_piece.isin(kit_doc).mean(),3), 'usage qty share', round(pu.loc[pu.ref_piece.isin(kit_doc),'quantite'].sum()/pu.quantite.sum(),3))
print('share of part lines whose ref is on ANY technician van (quantite>0):', round(pu.ref_piece.isin(set(sv.loc[sv.quantite>0,'ref'])).mean(),3))
# map visit to tech & check tech van inventory
# IDF
pi = pu[pu.intervention_id.str.startswith('INT-IDF')].merge(ii[['intervention_id','technicien','debut_dt','type']], on='intervention_id', how='left')
sv_pos = sv[sv.quantite>0].groupby(['technicien','ref']).size().reset_index().set_index(['technicien','ref']).index
pi['tech']=pi['technicien']; pi['ref']=pi['ref_piece']
pi['in_own_van'] = pd.MultiIndex.from_frame(pi[['tech','ref']]).isin(sv_pos)
print('IDF part lines:', len(pi), 'tech missing', pi.technicien.isna().sum(), 'in own van snapshot share:', round(pi.in_own_van.mean(),3))
print('IDF part lines ref in kit:', round(pi.ref.isin(kit_doc).mean(),3), 'in own van OR kit:', round((pi.in_own_van|pi.ref.isin(kit_doc)).mean(),3))
print('IDF part lines unknown tech:', pi.technicien.isna().mean().round(3))
# Platinum top refs not in kit / not on vans
print('\nTop used refs not in 2019 kit:')
notkit = pu[~pu.ref_piece.isin(kit_doc)]
print(notkit.groupby(['ref_piece']).agg(qty=('quantite','sum'), visits=('intervention_id','nunique')).sort_values('qty',ascending=False).head(25).to_string())
# notes/piece_a_commander
print('\nIDF resultat piece_a_commander:', (ii.resultat=='piece_a_commander').sum(), 'share depannage+revisite:', round((ii[ii.type.isin(['depannage','revisite'])].resultat=='piece_a_commander').mean(),3))
print('Lyon piece a commander:', (il.Résultat=='piece a commander').sum(), 'share DEP+RETOUR:', round((il[il.Type.isin(['DEP','RETOUR'])].Résultat=='piece a commander').mean(),3))
# mentions "pas dans le véhicule"
pat = r"pas dans le v[ée]hicule|pas dans le camion|absent du v[ée]hicule|pas sur le v[ée]hicule|manquant dans le v[ée]hicule"
print('IDF compte_rendu mentions not-in-van:', ii.compte_rendu.str.contains(pat, case=False, regex=True, na=False).sum())
print('Lyon observations mentions not-in-van:', il.Observations.str.contains(pat, case=False, regex=True, na=False).sum())

# Stock magasins
print('\n=== WAREHOUSE STOCK ===')
print('refs below threshold Gennevilliers:', (sm.stock_gennevilliers < sm.seuil_reappro).sum(), 'Venissieux:', (sm.stock_venissieux < sm.seuil_reappro).sum())
print('out of stock Gennevilliers:', (sm.stock_gennevilliers==0).sum(), 'Venissieux:', (sm.stock_venissieux==0).sum())
print('total stock value at buy price:')
sm2=sm.merge(cat[['ref','prix_achat_ht','prix_vente_ht']], on='ref', how='left')
print('Gennevilliers value', round((sm2.stock_gennevilliers*sm2.prix_achat_ht).sum(),0), 'Venissieux', round((sm2.stock_venissieux*sm2.prix_achat_ht).sum(),0))
# stockout of parts used frequently
usage = pu.groupby('ref_piece')['quantite'].sum().rename('used_qty').reset_index()
st = sm.merge(usage, left_on='ref', right_on='ref_piece', how='left').fillna({'used_qty':0})
print('top used parts with zero warehouse stock both sites:')
print(st[(st.stock_gennevilliers==0)&(st.stock_venissieux==0)].sort_values('used_qty',ascending=False).head(20)[['ref','used_qty','stock_gennevilliers','stock_venissieux','seuil_reappro']].to_string())
