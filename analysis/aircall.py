import pandas as pd, numpy as np
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 80); pd.set_option('display.max_rows', 150)
a = pd.read_csv('data/telephonie/appels_aircall.csv', low_memory=False)
a['dt'] = pd.to_datetime(a['date_heure'], errors='coerce')
print('shape', a.shape, 'cols', list(a.columns))
print('date range', a.dt.min(), a.dt.max(), 'null dt', a.dt.isna().sum())
print('file queues:', a.file.value_counts(dropna=False).to_dict())
print('decroche:', a.decroche.value_counts(dropna=False).to_dict(), 'missed rate', round((a.decroche=='non').mean(), 3))
print('attente_s stats:', a.attente_s.describe(percentiles=[.5,.75,.9,.95,.99]).round(1).to_dict())
print('duree_s stats:', a.duree_s.describe(percentiles=[.5,.9]).round(1).to_dict())
a['missed'] = a.decroche.eq('non')
print('\nby queue:')
print(a.groupby('file').agg(n=('missed','size'), missed=('missed','sum'), rate=('missed','mean'), wait_mean=('attente_s','mean'), wait_med=('attente_s','median'), dur_med=('duree_s','median')).round(2).sort_values('n', ascending=False).to_string())
a['year'] = a.dt.dt.year; a['month'] = a.dt.dt.to_period('M'); a['dow'] = a.dt.dt.day_name(); a['hour'] = a.dt.dt.hour
print('\nby year:'); print(a.groupby('year').agg(n=('missed','size'), missed=('missed','sum'), rate=('missed','mean'), wait=('attente_s','median')).round(3).to_string())
print('\nby year x queue missed rate:')
print(a.pivot_table(index='year', columns='file', values='missed', aggfunc=['size','mean']).round(3).to_string())
print('\nby day of week:')
dow_order = ['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday']
print(a.groupby('dow').agg(n=('missed','size'), missed=('missed','sum'), rate=('missed','mean'), wait=('attente_s','median')).reindex([d for d in dow_order if d in a.dow.unique()]).round(3).to_string())
print('\nby hour:')
print(a.groupby('hour').agg(n=('missed','size'), missed=('missed','sum'), rate=('missed','mean'), wait=('attente_s','median')).round(3).to_string())
print('\nMonday hours 8-10 (8:00-9:59):')
m = a[(a.dow=='Monday') & (a.hour.isin([8,9]))]
print('n', len(m), 'missed', m.missed.sum(), 'rate', round(m.missed.mean(),3))
print('\nTop day x hour slots by missed rate (n>=100):')
slot = a.groupby(['dow','hour']).agg(n=('missed','size'), missed=('missed','sum'), rate=('missed','mean'), wait=('attente_s','median'))
print(slot[slot.n>=100].sort_values('rate', ascending=False).head(20).round(3).to_string())
print('\nmonthly trend:')
mt = a.groupby('month').agg(n=('missed','size'), missed=('missed','sum'), rate=('missed','mean'), wait=('attente_s','median')).round(3)
print(mt.to_string())
print('\nclient_ref null:', a.client_ref.isna().sum(), 'share', round(a.client_ref.isna().mean(), 3))
print('motif null:', a.motif.isna().sum(), 'share', round(a.motif.isna().mean(), 3), 'value counts:', a.motif.value_counts(dropna=False).head(15).to_dict())
print('note null:', a.note.isna().sum(), 'share', round(a.note.isna().mean(), 3))
print('agent null:', a.agent.isna().sum(), 'share', round(a.agent.isna().mean(), 3), 'n agents', a.agent.nunique())
print('\nmissed calls: client_ref null share', round(a.loc[a.missed,'client_ref'].isna().mean(),3), 'motif null', round(a.loc[a.missed,'motif'].isna().mean(),3))
print('answered calls: client_ref null share', round(a.loc[~a.missed,'client_ref'].isna().mean(),3))
# estimated lost calls per month and annualized
print('\nTotal missed calls:', int(a.missed.sum()), 'over months', a.month.nunique(), 'per month', round(a.missed.sum()/a.month.nunique(),0), 'annualized', round(a.missed.sum()/a.month.nunique()*12,0))
# answer time / missed by wait threshold: if wait > 20s?
print('\nwait for missed vs answered:', a.groupby('missed')['attente_s'].describe(percentiles=[.5,.9]).round(1).to_string())
# rows missing queue
print('\nfile null:', a.file.isna().sum(), 'if file blank -> values:', a.loc[a.file.isna(),'missed'].mean())
# peak volume by hour x day
print('\nTop 15 busy slots:')
print(slot.sort_values('n', ascending=False).head(15).round(1).to_string())
# call duration vs missed (should be 0)
print('\nanswered duration mean:', a.loc[~a.missed,'duree_s'].mean().round(1), 'total answered hours:', round(a.loc[~a.missed,'duree_s'].sum()/3600,0))
# total calls per day average
print('avg calls/day:', round(len(a)/a.dt.dt.normalize().nunique(),1), 'days', a.dt.dt.normalize().nunique())
# clients calling multiple times in same day (repeat) - maybe too much; skip
# top note keywords for missed
print('\nTop notes for missed calls:')
print(a.loc[a.missed,'note'].dropna().astype(str).str.slice(0,80).value_counts().head(15).to_dict())
print('\nTop notes for answered calls:')
print(a.loc[~a.missed,'note'].dropna().astype(str).str.slice(0,80).value_counts().head(15).to_dict())
