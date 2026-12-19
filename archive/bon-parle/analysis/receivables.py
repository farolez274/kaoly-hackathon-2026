import pandas as pd, numpy as np
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 80); pd.set_option('display.max_rows', 150)

def rd(p, lyon=False):
    return pd.read_csv('data/' + p, sep=';' if lyon else ',', encoding='utf-8-sig' if lyon else 'utf-8', low_memory=False)
def frnum(s):
    return pd.to_numeric(pd.Series(s).astype(str).str.replace('\u00a0', '', regex=False).str.replace(' ', '', regex=False).str.replace(',', '.', regex=False), errors='coerce')
def ldate(s):
    return pd.to_datetime(s, dayfirst=True, format='mixed', errors='coerce')

fi = rd('finance/factures_idf_sage.csv')
for c in ['date_facture', 'date_echeance', 'date_reglement']:
    fi[c] = pd.to_datetime(fi[c], errors='coerce')
fl = rd('finance/factures_lyon_ebp.csv', True).rename(columns={'N° pièce': 'numero', 'Date': 'date_facture', 'Code client': 'client_ref', 'Nature': 'nature', 'Réf. bon': 'intervention_id', 'Total HT': 'ht_s', 'Total TTC': 'ttc_s', 'Echéance': 'date_echeance', 'Réglée le': 'date_reglement', 'Relances': 'nb_relances'})
fl['montant_ht'] = frnum(fl['ht_s']).round(2); fl['montant_ttc'] = frnum(fl['ttc_s']).round(2)
for c in ['date_facture', 'date_echeance', 'date_reglement']:
    fl[c] = ldate(fl[c])
fl['nature'] = fl['nature'].str.lower()
fi['montant_ttc'] = pd.to_numeric(fi['montant_ttc'], errors='coerce')
fi['nb_relances'] = pd.to_numeric(fi['nb_relances'], errors='coerce').fillna(0).astype(int)
fl['nb_relances'] = pd.to_numeric(fl['nb_relances'], errors='coerce').fillna(0).astype(int)

asof = pd.Timestamp('2026-12-01')
for n, df in [('IDF', fi), ('Lyon', fl)]:
    df['unpaid'] = df['date_reglement'].isna()
    df['overdue_days'] = np.where(df['unpaid'], (asof - df['date_echeance']).dt.days, np.nan)
    print(f'\n=== {n} INVOICES ===')
    print('n', len(df), 'unpaid', df.unpaid.sum(), 'unpaid HT', round(df.loc[df.unpaid, 'montant_ht'].sum(), 0), 'unpaid TTC', round(df.loc[df.unpaid, 'montant_ttc'].sum(), 0))
    print('total HT', round(df.montant_ht.sum(), 0), 'total TTC', round(df.montant_ttc.sum(), 0))
    print('unpaid by year of invoice:', df[df.unpaid].groupby(df.loc[df.unpaid, 'date_facture'].dt.year).agg(n=('numero', 'size'), ht=('montant_ht', 'sum'), ttc=('montant_ttc', 'sum')).round(0).to_dict('index'))
    print('unpaid by nature:'); print(df[df.unpaid].groupby('nature').agg(n=('numero', 'size'), ht=('montant_ht', 'sum'), ttc=('montant_ttc', 'sum')).round(0).to_string())
    b = pd.cut(df['overdue_days'], bins=[-1e9, -1, 0, 30, 60, 90, 180, 365, 1e9], labels=['not_due', 'due_today', '1-30', '31-60', '61-90', '91-180', '181-365', '>365'])
    print('unpaid aging buckets (overdue days at 2026-12-01):')
    print(df[df.unpaid].groupby(b[df.unpaid], observed=False).agg(n=('numero', 'size'), ht=('montant_ht', 'sum'), ttc=('montant_ttc', 'sum')).round(0).to_string())
    print('unpaid with no reminder:', (df.unpaid & (df.nb_relances == 0)).sum(), 'HT', round(df.loc[df.unpaid & (df.nb_relances == 0), 'montant_ht'].sum(), 0), 'TTC', round(df.loc[df.unpaid & (df.nb_relances == 0), 'montant_ttc'].sum(), 0))
    print('unpaid by nb_relances:', df[df.unpaid].groupby('nb_relances').agg(n=('numero', 'size'), ht=('montant_ht', 'sum')).round(0).to_dict('index'))
    overdue = df[df.unpaid & (df.overdue_days > 0)]
    print('overdue unpaid n', len(overdue), 'HT', round(overdue.montant_ht.sum(), 0), 'no reminder among overdue:', (overdue.nb_relances == 0).sum(), 'HT', round(overdue.loc[overdue.nb_relances == 0, 'montant_ht'].sum(), 0))
    print('overdue >90 days n', (overdue.overdue_days > 90).sum(), 'HT', round(overdue.loc[overdue.overdue_days > 90, 'montant_ht'].sum(), 0), 'TTC', round(overdue.loc[overdue.overdue_days > 90, 'montant_ttc'].sum(), 0))
    print('overdue >365 days n', (overdue.overdue_days > 365).sum(), 'HT', round(overdue.loc[overdue.overdue_days > 365, 'montant_ht'].sum(), 0))
    print('top 12 debtors by TTC:')
    print(overdue.groupby('client_ref').agg(n=('numero', 'size'), ht=('montant_ht', 'sum'), ttc=('montant_ttc', 'sum'), oldest=('overdue_days', 'max'), rem=('nb_relances', 'mean')).sort_values('ttc', ascending=False).head(12).round(0).to_string())
    paid = df[df.date_reglement.notna()].copy()
    paid['late_days'] = (paid.date_reglement - paid.date_echeance).dt.days
    print('paid invoices late stats (days vs due date):', paid.late_days.describe(percentiles=[.25, .5, .75, .9]).round(1).to_dict())
    print('paid share late (>0):', round((paid.late_days > 0).mean(), 3), 'share >30d late:', round((paid.late_days > 30).mean(), 3), 'mean late among late:', round(paid.loc[paid.late_days > 0, 'late_days'].mean(), 1))
    print('paid by nature late mean:', paid.groupby('nature')['late_days'].mean().round(1).to_dict())
    print('paid payment delay trend by year:', paid.groupby(paid.date_facture.dt.year)['late_days'].agg(['count', 'median', 'mean']).round(1).to_dict('index'))

# combined
allinv = pd.concat([fi.assign(branch='IDF'), fl.assign(branch='Lyon')], ignore_index=True)
un = allinv[allinv.unpaid]
print('\n=== COMBINED RECEIVABLES as of 2026-12-01 ===')
print('unpaid total n', len(un), 'HT', round(un.montant_ht.sum(), 0), 'TTC', round(un.montant_ttc.sum(), 0))
print('unpaid overdue >0 TTC', round(un.loc[un.overdue_days > 0, 'montant_ttc'].sum(), 0), 'not yet due TTC', round(un.loc[un.overdue_days <= 0, 'montant_ttc'].sum(), 0))
print('by branch:', un.groupby('branch').agg(n=('numero', 'size'), ht=('montant_ht', 'sum'), ttc=('montant_ttc', 'sum')).round(0).to_dict('index'))
# DSO with TTC revenue trailing 12 months Dec 2025-Nov 2026
ttm = allinv[(allinv.date_facture >= '2025-12-01') & (allinv.date_facture <= asof)]
print('TTM invoice TTC (Dec25-Nov26):', round(ttm.montant_ttc.sum(), 0), 'HT', round(ttm.montant_ht.sum(), 0), 'days', (asof - pd.Timestamp('2025-12-01')).days)
dso = un.montant_ttc.sum() / ttm.montant_ttc.sum() * 365
print('DSO (unpaid TTC / TTM TTC revenue * 365):', round(dso, 1), 'days')
print('DSO if only overdue:', round(un.loc[un.overdue_days > 0, 'montant_ttc'].sum() / ttm.montant_ttc.sum() * 365, 1))
# top 20 combined debtors
print('\nTop 20 combined overdue debtors:')
top = allinv[allinv.unpaid & (allinv.overdue_days > 0)].groupby(['branch', 'client_ref']).agg(n=('numero', 'size'), ttc=('montant_ttc', 'sum'), oldest=('overdue_days', 'max'), avg_rel=('nb_relances', 'mean')).sort_values('ttc', ascending=False).head(20).round(0)
print(top.to_string())
# concentration
od = allinv[allinv.unpaid & (allinv.overdue_days > 0)].groupby('client_ref')['montant_ttc'].sum().sort_values(ascending=False)
print('\nOverdue debtor concentration: top10 share', round(od.head(10).sum() / od.sum(), 3), 'top50 share', round(od.head(50).sum() / od.sum(), 3), 'n debtors', len(od))
# Old invoices > 12 months still unpaid with 0 reminders
old0 = un[(un.overdue_days > 180) & (un.nb_relances == 0)]
print('unpaid overdue >180d with 0 reminders: n', len(old0), 'TTC', round(old0.montant_ttc.sum(), 0))
# Paid after how long? DSO by branch using paid history? compute average collection days (date_reglement-date_facture)
paidall = allinv[allinv.date_reglement.notna()].copy()
paidall['coll_days'] = (paidall.date_reglement - paidall.date_facture).dt.days
print('\nActual paid collection days (pay date - invoice date) by branch:', paidall.groupby('branch')['coll_days'].agg(['count', 'median', 'mean']).round(1).to_dict('index'))
print('by year/branch:', paidall.groupby(['branch', paidall.date_facture.dt.year])['coll_days'].agg(['median', 'mean']).round(1).to_dict('index'))
allinv.to_pickle('analysis/out/allinv.pkl')
