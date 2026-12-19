import pandas as pd, numpy as np
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 80); pd.set_option('display.max_rows', 150)
d = pd.read_csv('data/commerce/devis.csv', encoding='utf-8')
for c in ['date_demande', 'date_envoi', 'date_reponse']:
    d[c] = pd.to_datetime(d[c], errors='coerce')
asof = pd.Timestamp('2026-12-01')
print('=== DEVIS OVERVIEW ===')
print('n', len(d), 'total HT', round(d.montant_ht.sum(), 0), 'mean', round(d.montant_ht.mean(), 1), 'median', d.montant_ht.median())
print('by statut:'); print(d.groupby('statut').agg(n=('devis_id', 'size'), ht=('montant_ht', 'sum'), mean=('montant_ht', 'mean')).round(0).to_string())
print('\nby agence x statut (count):'); print(pd.crosstab(d.agence, d.statut, margins=True))
print('\nby agence x statut value:'); print(d.pivot_table(index='agence', columns='statut', values='montant_ht', aggfunc='sum', fill_value=0).round(0))
print('\naccepted value / (accepted+refused) value:', round(d.loc[d.statut=='accepte','montant_ht'].sum() / d.loc[d.statut.isin(['accepte','refuse']),'montant_ht'].sum(), 3))
print('acceptance by count (decided):', round((d.loc[d.statut.isin(['accepte','refuse']),'statut']=='accepte').mean(), 3))
print('\nby origine:'); print(d.groupby('origine').agg(n=('devis_id','size'), ht=('montant_ht','sum'), acc_rate=('statut', lambda s: round((s=='accepte').sum()/max(1, s.isin(['accepte','refuse']).sum()), 3))).to_string())
print('\nby objet:'); print(d.groupby('objet').agg(n=('devis_id','size'), ht=('montant_ht','sum'), acc_rate=('statut', lambda s: round((s=='accepte').sum()/max(1, s.isin(['accepte','refuse']).sum()), 3))).round(3).sort_values('ht', ascending=False).to_string())
print('\nby year of demande:'); print(d.groupby(d.date_demande.dt.year).agg(n=('devis_id','size'), ht=('montant_ht','sum'), acc_rate=('statut', lambda s: round((s=='accepte').sum()/max(1, s.isin(['accepte','refuse']).sum()), 3)), sent_share=('date_envoi', lambda s: round(s.notna().mean(),3))).round(3).to_string())
d['send_delay'] = (d.date_envoi - d.date_demande).dt.days
print('\n=== SEND DELAY ===')
print('overall sent', d.date_envoi.notna().sum(), 'of', len(d), 'delay stats:', d.send_delay.describe(percentiles=[.5,.75,.9,.95,.99]).round(1).to_dict())
print('delay by agence:', d.groupby('agence')['send_delay'].agg(['count','median','mean', lambda s: round((s>7).mean(),3)]).round(1).to_dict('index'))
print('delay by year:', d.groupby(d.date_demande.dt.year)['send_delay'].agg(['count','median','mean', lambda s: round((s>7).mean(),3)]).round(1).to_dict('index'))
print('delay by objet:\n', d.groupby('objet')['send_delay'].agg(['count','median','mean']).round(1).to_string())
b = pd.cut(d.send_delay, [-1, 0, 2, 7, 14, 30, 1e9], labels=['same_day', '1-2d', '3-7d', '8-14d', '15-30d', '>30d'])
print('\nacceptance rate & value by send delay bucket:')
x = d[d.date_envoi.notna()].copy(); x['delay_bucket'] = pd.cut(x.send_delay, [-1, 0, 2, 7, 14, 30, 1e9], labels=['same_day', '1-2d', '3-7d', '8-14d', '15-30d', '>30d'])
print(x.groupby('delay_bucket', observed=False).agg(n=('devis_id','size'), ht=('montant_ht','sum'), acc_rate=('statut', lambda s: round((s=='accepte').sum()/max(1, s.isin(['accepte','refuse']).sum()),3)), no_resp=('statut', lambda s: round((s=='sans_reponse').mean(),3))).to_string())
print('\nlate sent quotes >7d: n', (d.send_delay>7).sum(), 'value', round(d.loc[d.send_delay>7,'montant_ht'].sum(),0))
print('accepted value among >7d delay:', round(d.loc[(d.send_delay>7)&(d.statut=='accepte'),'montant_ht'].sum(),0))
print('refused/sans reponse value >7d:', round(d.loc[(d.send_delay>7)&(d.statut.isin(['refuse','sans_reponse'])),'montant_ht'].sum(),0))

print('\n=== UNSENT & PENDING (as of 2026-12-01) ===')
for st in ['a_envoyer', 'en_attente', 'sans_reponse']:
    s = d[d.statut==st].copy()
    s['age_days'] = (asof - s.date_demande).dt.days
    print(f'\n{st}: n {len(s)} HT {s.montant_ht.sum():.0f} median {s.montant_ht.median():.0f} age days median {s.age_days.median():.0f} mean {s.age_days.mean():.1f} >30d: {(s.age_days>30).sum()} ({(s.age_days>30).mean():.2f}) value {(s.loc[s.age_days>30,"montant_ht"].sum()):.0f}')
    print(' by agence:', s.groupby('agence').agg(n=('devis_id','size'), ht=('montant_ht','sum'), age_med=('age_days','median')).round(0).to_dict('index'))
    print(' by year:', s.groupby(s.date_demande.dt.year).agg(n=('devis_id','size'), ht=('montant_ht','sum')).round(0).to_dict('index'))
    print(' oldest 8:'); print(s.sort_values('age_days', ascending=False)[['devis_id','agence','client_ref','date_demande','date_envoi','objet','montant_ht','age_days','redige_par']].head(8).to_string())
# a_envoyer without date_envoi by definition; en_attente has date_envoi?
print('\na_envoyer date_envoi nonnull:', d.loc[d.statut=='a_envoyer','date_envoi'].notna().sum(), 'en_attente date_envoi null:', d.loc[d.statut=='en_attente','date_envoi'].isna().sum())
print('en_attente age since envoi median:', (asof - d.loc[d.statut=='en_attente','date_envoi']).dt.days.median() if d.loc[d.statut=='en_attente','date_envoi'].notna().any() else None)
# time to response
d['resp_delay'] = (d.date_reponse - d.date_envoi).dt.days
print('\nresponse delay days for decided:', d.loc[d.statut.isin(['accepte','refuse']), 'resp_delay'].describe(percentiles=[.5,.9]).round(1).to_dict())
# quotes linked to interventions
print('\nintervention_liee nonnull:', d.intervention_liee.notna().sum(), 'statut:', d[d.intervention_liee.notna()].statut.value_counts().to_dict(), 'acceptance:', round((d.loc[d.intervention_liee.notna()&d.statut.isin(['accepte','refuse']),'statut']=='accepte').mean(),3))
print('intervention_liee values prefix:', d.intervention_liee.dropna().astype(str).str[:3].value_counts().head(10).to_dict())
# top authors
print('\nTop redige_par by count and accepted value:')
print(d.groupby('redige_par').agg(n=('devis_id','size'), ht=('montant_ht','sum'), acc=('statut', lambda s: (s=='accepte').sum()), dec=('statut', lambda s: s.isin(['accepte','refuse']).sum())).assign(acc_rate=lambda z: (z.acc/z.dec).round(3)).sort_values('n', ascending=False).head(15).to_string())
# quote volume vs intervention visits: quotes linked to intervention vs created from depannage
print('\nquote mean by statut:'); print(d.groupby('statut')['montant_ht'].describe(percentiles=[.5,.9]).round(0).to_string())
d.to_pickle('analysis/out/devis.pkl')
