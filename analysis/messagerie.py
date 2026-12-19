import pandas as pd, numpy as np, json
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 80); pd.set_option('display.max_rows', 150)

em = pd.read_json('data/messagerie/courriels.jsonl', lines=True)
print('EMAILS shape', em.shape, 'cols', list(em.columns))
print(em.head(3).to_string())
em['dt'] = pd.to_datetime(em['date'], errors='coerce')
print('date range', em.dt.min(), em.dt.max(), 'null', em.dt.isna().sum())
print('\nby boite:'); print(em.groupby('boite').size().sort_values(ascending=False).to_string())
em['year'] = em.dt.dt.year; em['month'] = em.dt.dt.to_period('M')
print('\nby year x boite:'); print(pd.crosstab(em.boite, em.year).to_string())
print('\nper business day (total / 522 weekdays):', round(len(em)/522,1), 'par an:', round(len(em)/2,0))
stem = em.objet.fillna('').str.lower()
cats = {
 'facture': r'facture|facturation|avoir|note de d|r.clam',
 'relance_paiement': r'relance|impay|retard de paiement|paiement|virement|ch.que|pr.lev',
 'devis': r'devis|estimation|travaux',
 'contrat': r'contrat|renouvellement|r.sili|abonnement|maintenance',
 'panne_intervention': r'panne|intervention|d.pannage|passage|technicien|r.paration|d.placement',
 'piece': r'pi.ce|commande pi|approvision|livraison pi|stock',
 'garantie': r'garantie|constructeur|fabricant',
 'fluide_fgas': r'fluide|f.?gas|tanch.it|contr.le|attestation',
 'recrutement_rh': r'candidature|recrutement|contrat de travail|paie|cong',
 'plainte_client': r'plainte|m.content|insatisfait|litige|remboursement|erreur de facturation',
}
for k, pat in cats.items():
    em[k] = stem.str.contains(pat, regex=True)
print('\nsubject category hits (rows can match multiple):')
print(em[list(cats)].sum().sort_values(ascending=False).to_string())
print('\ncategory share by boite (% of boite volume):')
print((em.groupby('boite')[list(cats)].mean()*100).round(1).sort_values('facture', ascending=False).to_string())
print('\nattachments: non-empty share', round(em.pieces_jointes.astype(str).str.len().gt(2).mean(), 3))
print('attachment sample:', em.pieces_jointes.dropna().head(5).tolist())
# threads
print('\nthreads:', em.thread.nunique(), 'mean msgs per thread', round(len(em)/em.thread.nunique(), 2))
print('thread size dist:', em.groupby('thread').size().value_counts().sort_index().head(10).to_dict())
# internal vs external senders
print('\ntop 15 senders:', em.de.value_counts().head(15).to_dict())
print('internal (@brevane) share:', round(em.de.str.contains('brevane', case=False, na=False).mean(), 3))
# response from internal to external? top domains
print('top 15 recipient domains:', em.a.astype(str).str.extract(r'@([\w\.-]+)')[0].str.lower().value_counts().head(15).to_dict())
# threads opened per month / avg
print('\nmonthly email volume:', em.groupby('month').size().to_dict())
# duplicates? id unique
print('unique ids', em.id.nunique(), 'rows', len(em))
# avg emails per business day per mailbox
print('\nAvg per business day (522 weekdays over 2 yrs):')
print((em.groupby('boite').size()/522).round(1).sort_values(ascending=False).to_string())
# teams
tm = pd.read_json('data/messagerie/teams.jsonl', lines=True)
tm['dt'] = pd.to_datetime(tm['date'], errors='coerce')
print('\n\nTEAMS shape', tm.shape, 'cols', list(tm.columns))
print('range', tm.dt.min(), tm.dt.max(), 'canal:', tm.canal.value_counts().to_dict())
print('authors:', tm.auteur.nunique(), 'top10:', tm.auteur.value_counts().head(10).to_dict())
print('replies share:', round(tm.reponse_a.notna().mean(),3), 'thread roots:', tm.reponse_a.isna().sum())
print('by canal:'); print(tm.groupby('canal').agg(n=('id','size'), authors=('auteur','nunique'), replies=('reponse_a', lambda s: round(s.notna().mean(),2))).to_string())
print('by year x canal:'); print(pd.crosstab(tm.canal, tm.year if 'year' in tm else tm.dt.dt.year).to_string())
print('per business day:', round(len(tm)/522,1), 'total per year', round(len(tm)/2,0))
txt = tm.texte.fillna('').str.lower()
tcats = {
 'panne_piece': r'panne|pi.ce|manquant|rupture|stock|r.assort|commande',
 'planning_dispatch': r'planning|planifi|dispo|absence|cong|remplacement|tourn.e',
 'facture_devis': r'facture|devis|avoir|r.glement|paiement|relance',
 'client_mec_content': r'm.content|plainte|r.clam|insatisfait|col.re',
 'contrat': r'contrat|renouvellement|r.sili|expir',
 'tech_terrain': r'technicien|intervention|d.pannage|sur site|rapport|papier|appli',
 'urgent': r'urgent|asap|tout de suite|imm.diat|critique|p1',
 'vehicule_outillage': r'v.hicule|camion|van|outil|kit|entretien v',
 'sst_rh': r'sst|accident|s.curit|formation|recrutement|candidat',
 'fluides': r'fluide|tanch|fgas|f.?gas|attestation',
}
for k, pat in tcats.items():
    tm[k] = txt.str.contains(pat, regex=True)
print('\nTeams category hits:'); print(tm[list(tcats)].sum().sort_values(ascending=False).to_string())
print('\ncategory share by channel (%):'); print((tm.groupby('canal')[list(tcats)].mean()*100).round(1).to_string())
tm['hour'] = tm.dt.dt.hour; tm['dow'] = tm.dt.dt.day_name()
print('\nTeams hour distribution:', tm.hour.value_counts().sort_index().to_dict())
print('after 18h or before 8h share:', round(((tm.hour>=18)|(tm.hour<8)).mean(),3), 'weekend share:', round(tm.dow.isin(['Saturday','Sunday']).mean(),3))
print('top 20 authors with count:'); print(tm.auteur.value_counts().head(20).to_string())
print('top 10 channels texts sample:')
for ch in tm.canal.unique():
    print('\n--', ch, '--')
    print(tm.loc[tm.canal==ch, 'texte'].head(5).str.slice(0,140).tolist())
