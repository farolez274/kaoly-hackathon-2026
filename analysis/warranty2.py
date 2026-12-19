import pandas as pd, numpy as np
pd.set_option('display.width',250); pd.set_option('display.max_columns',80); pd.set_option('display.max_rows',120)
def rd(p, lyon=False): return pd.read_csv('data/'+p, sep=';' if lyon else ',', encoding='utf-8-sig' if lyon else 'utf-8', low_memory=False)
gar=rd('stock/garanties_constructeur.csv'); cat=rd('stock/catalogue_pieces.csv'); pu=rd('interventions/pieces_utilisees.csv'); parc=rd('parc/parc_equipements.csv')
ii=pd.read_csv('data/interventions/interventions_idf.csv', low_memory=False).drop_duplicates(); il=rd('interventions/interventions_lyon.csv', True)
ii['date']=pd.to_datetime(ii['debut_intervention'], errors='coerce').dt.normalize()
il['date']=pd.to_datetime(il['Date interv'], dayfirst=True, format='mixed', errors='coerce')
# events
pui = pu[pu.intervention_id.str.startswith('INT-IDF')].merge(ii[['intervention_id','date','equipement_id']], on='intervention_id', how='left'); pui['branch']='IDF'
pul = pu[~pu.intervention_id.str.startswith('INT-IDF')].merge(il[['N° bon','date']].rename(columns={'N° bon':'intervention_id'}), on='intervention_id', how='left'); pul['equipement_id']=np.nan; pul['branch']='Lyon'
# map Lyon equipment via pieces? pieces_utilisees Lyon has no equip id; visit Matériel EQ:
pul = pul.merge(il[['N° bon','Matériel']].rename(columns={'N° bon':'intervention_id','Matériel':'equipement_id'}), on='intervention_id', how='left', suffixes=('_x',''))
pul['equipement_id']=pul['equipement_id'].where(pul['equipement_id'].astype(str).str.startswith('EQ-'), np.nan)
all = pd.concat([pui[['intervention_id','ref_piece','quantite','date','equipement_id','branch']], pul[['intervention_id','ref_piece','quantite','date','equipement_id','branch']]], ignore_index=True)
print('events', len(all), 'Lyon mat EQ matched', all.loc[all.branch=='Lyon','equipement_id'].notna().sum(), 'of', (all.branch=='Lyon').sum())
all=all.merge(cat[['ref','libelle','famille','marque','prix_achat_ht','prix_vente_ht']], left_on='ref_piece', right_on='ref', how='left')
all=all.merge(parc[['equipement_id','marque','date_mise_en_service','vendu_par_brevane']].rename(columns={'marque':'eq_marque'}), on='equipement_id', how='left')
all['install_dt']=pd.to_datetime(all.date_mise_en_service, errors='coerce', format='mixed')
all['age']=(all.date-all.install_dt).dt.days/30.44
wm={'Polarys':24,'Glacéo':24,'Vulcane':24,'Frigonord':12,'Thermaline':12,'Inoxa':12,'Kalda':12}
all['warr']=all.eq_marque.map(wm)
all['within']=(all.age>=0)&(all.age<=all.warr)
excl=['FLUID','FILTR','JOINT','SONDE','THERM','CONTA','CONDO']
all['family_ok']=~all.famille.isin(excl)
keys=set(gar.intervention_id+'|'+gar.ref_piece)
all['claimed']=(all.intervention_id+'|'+all.ref_piece).isin(keys)
all['claim_value']=all.prix_achat_ht+65
cand=all[all.family_ok & all.within & (~all.claimed)]
print('\nEligible unclaimed events:', len(cand), 'value', round(cand.claim_value.sum(),0), 'parts', round(cand.prix_achat_ht.sum(),0), 'labor allowance', 65*len(cand))
print('by branch:', cand.groupby('branch').agg(n=('ref_piece','size'), val=('claim_value','sum')).round(0).to_dict('index'))
print('by year:', cand.assign(y=cand.date.dt.year).groupby('y').agg(n=('ref_piece','size'), val=('claim_value','sum')).round(0).to_dict('index'))
print('by manufacturer:', cand.groupby('eq_marque').agg(n=('ref_piece','size'), val=('claim_value','sum')).round(0).to_string())
print('by famille:', cand.groupby('famille').agg(n=('ref_piece','size'), val=('claim_value','sum')).round(0).sort_values('val',ascending=False).to_string())
print('\nAll eligible within warranty (claimed + unclaimed):', (all.family_ok & all.within).sum(), 'value', round(all.loc[all.family_ok & all.within,'claim_value'].sum(),0))
print('of which claimed:', (all.family_ok & all.within & all.claimed).sum())
# sensitivity: restrict to families observed in existing claims (9)
obs=['COMP','REGUL','ELECV','VEVAP','POMPE','VCOND','RESIS','GENVA','SURCH']
cand2=all[all.famille.isin(obs) & all.within & (~all.claimed)]
print('Conservative missed (families observed in claims):', len(cand2), 'value', round(cand2.claim_value.sum(),0))
print('\nUnknown equip/install among part events:', all.equipement_id.isna().sum(), all.install_dt.isna().sum(), 'of', len(all))
print('Events eligible excluded due missing install date:', (all.family_ok & all.install_dt.isna()).sum(), 'value potential', round(all.loc[all.family_ok & all.install_dt.isna(),'claim_value'].sum(),0))
# claims claim count per year & branch
gar['date_demande']=pd.to_datetime(gar.date_demande, errors='coerce')
print('\nExisting claims by year:', gar.date_demande.dt.year.value_counts().sort_index().to_dict())
print('Existing claims by branch (IDF vs Lyon intervention prefix):', gar.intervention_id.str.startswith('INT-IDF').map({True:'IDF',False:'Lyon'}).value_counts().to_dict())
# claim value total recovery: accepted + pending
print('Claimed total', round(gar.montant_reclame_ht.sum(),0), 'received', round(gar.avoir_ht.sum(),0), 'pending', round(gar.loc[gar.statut=='en attente','montant_reclame_ht'].sum(),0), 'refused late', round(gar.loc[gar.statut.str.contains('hors délai'),'montant_reclame_ht'].sum(),0), 'refused other', round(gar.loc[gar.statut=='refusée','montant_reclame_ht'].sum(),0))
# actual recovery rate on decided (excl pending): accepted amount / (accepted + refused + refused late)?
dec=gar[gar.statut!='en attente']
print('decided claims', len(dec), 'accepted share by count', round((dec.statut=='acceptée').mean(),3), 'claimed refused total', round(dec.loc[dec.statut!='acceptée','montant_reclame_ht'].sum(),0))
