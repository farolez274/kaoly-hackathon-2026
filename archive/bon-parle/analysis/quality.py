import pandas as pd
pd.set_option('display.width',250); pd.set_option('display.max_columns',50)
def rd(p, lyon=False): return pd.read_csv('data/'+p, sep=';' if lyon else ',', encoding='utf-8-sig' if lyon else 'utf-8', low_memory=False)
ii=rd('interventions/interventions_idf.csv'); il=rd('interventions/interventions_lyon.csv', True)
print('ii rows', len(ii), 'unique ids', ii.intervention_id.nunique(), 'dup rows', ii.intervention_id.duplicated().sum())
d = ii[ii.intervention_id.duplicated(keep=False)].sort_values('intervention_id')
print('duplicated ids count:', d.intervention_id.nunique())
print(d[['intervention_id','date_demande','client_ref','equipement_id','type','debut_intervention','technicien','statut','resultat','duree_sur_site_min']].head(30).to_string())
print('\nAre duplicated rows exact?', d.drop_duplicates().shape[0], 'of', len(d))
print('duplicate group sizes:', d.groupby('intervention_id').size().value_counts().to_dict())
print('\nLyon rows', len(il), 'unique', il['N° bon'].nunique(), 'dup', il['N° bon'].duplicated().sum())
dl = il[il['N° bon'].duplicated(keep=False)].sort_values('N° bon')
print('Lyon duplicated ids:', dl['N° bon'].nunique() if len(dl) else 0)
print(dl[['N° bon','Date demande','Code client','Matériel','Type','Tech','Date interv','Durée','Etat','Résultat']].head(20).to_string() if len(dl) else '')
print('\nOther dup checks:')
checks = [('factures_idf','finance/factures_idf_sage.csv','numero',False),('factures_lyon','finance/factures_lyon_ebp.csv','N° pièce',True),('parc','parc/parc_equipements.csv','equipement_id',False),('contrats','contrats/contrats_maintenance.csv','contrat_id',False),('devis','commerce/devis.csv','devis_id',False),('pieces','interventions/pieces_utilisees.csv','intervention_id',False)]
for name, path, col, ly in checks:
    df=rd(path, ly)
    print(name, len(df), df[col].nunique(), 'dups', df[col].duplicated().sum())
