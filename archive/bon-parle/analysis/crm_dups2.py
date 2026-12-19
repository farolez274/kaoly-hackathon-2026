import pandas as pd, numpy as np
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 80); pd.set_option('display.max_rows', 150)
def rd(p, lyon=False):
    return pd.read_csv('data/' + p, sep=';' if lyon else ',', encoding='utf-8-sig' if lyon else 'utf-8', low_memory=False)
def norm_siret(s):
    return s.astype(str).str.replace(' ', '', regex=False).str.replace('\u00a0', '', regex=False).str.strip().replace({'nan': np.nan, '': np.nan})
ci = rd('crm/clients_idf_sellsy.csv'); cl = rd('crm/clients_lyon_ebp.csv', True)
ci['siret_n'] = norm_siret(ci['siret']); cl['siret_n'] = norm_siret(cl['Siret'])
ci['date_creation'] = pd.to_datetime(ci['date_creation'], errors='coerce')
ci['newbatch'] = ci['id_client'].str.startswith('CLI-3')
print('CLI-3xxxx accounts:', ci.newbatch.sum(), 'siret dup with other IDF', (ci[ci.newbatch].siret_n.isin(ci[~ci.newbatch].siret_n)).sum(), 'in Lyon CRM', ci[ci.newbatch].siret_n.isin(cl.siret_n).sum())
print('CLI-3xxxx creation dates:', ci.loc[ci.newbatch,'date_creation'].describe().to_dict())
allinv = pd.read_pickle('analysis/out/allinv.pkl')
inv = allinv[allinv.branch=='IDF']
g = inv.groupby('client_ref').agg(n=('numero','size'), ht=('montant_ht','sum'), unpaid=('unpaid','sum'), unpaid_ht=('montant_ht', lambda s: s[inv.loc[s.index,'unpaid']].sum()) if False else ('montant_ht','size'))
# simpler
inv['unpaid_ht'] = np.where(inv.unpaid, inv.montant_ht, 0)
g = inv.groupby('client_ref').agg(n=('numero','size'), ht=('montant_ht','sum'), unpaid_n=('unpaid','sum'), unpaid_ht=('unpaid_ht','sum'), first=('date_facture','min'), last=('date_facture','max'))
nb = ci[ci.newbatch].merge(g, left_on='id_client', right_index=True, how='left')
old = ci[~ci.newbatch].merge(g, left_on='id_client', right_index=True, how='left')
print('CLI-3xxxx with invoices:', nb.n.notna().sum(), 'of', len(nb), 'revenue', round(nb.ht.sum(),0), 'unpaid HT', round(nb.unpaid_ht.sum(),0))
print('Other IDF accounts with invoices:', old.n.notna().sum(), 'revenue', round(old.ht.sum(),0))
dupg = ci[ci.siret_n.notna() & ci.siret_n.duplicated(keep=False)].sort_values('siret_n')
print('\nDuplicate SIRET pairs newbatch vs old:')
print(dupg.groupby('siret_n').agg(n=('id_client','size'), n_new=('newbatch','sum')).n_new.value_counts().to_dict())
# examples revenue split
pairs = dupg.groupby('siret_n').filter(lambda x: x.newbatch.any() and (~x.newbatch).any())
m = pairs[['id_client','raison_sociale','siret_n','newbatch']].merge(g, left_on='id_client', right_index=True, how='left')
print('Pairs old/new count:', pairs.siret_n.nunique(), 'revenue new', round(m.loc[m.newbatch,'ht'].sum(),0), 'revenue old', round(m.loc[~m.newbatch,'ht'].sum(),0), 'unpaid new', round(m.loc[m.newbatch,'unpaid_ht'].sum(),0), 'unpaid old', round(m.loc[~m.newbatch,'unpaid_ht'].sum(),0))
print(m.head(20).to_string())
# unpaid on new batch accounts with no history
print('\nAll newbatch accounts summary: with invoices', nb.n.notna().sum(), 'unpaid invoices', int(nb.unpaid_n.fillna(0).sum()), 'unpaid HT', round(nb.unpaid_ht.fillna(0).sum(),0))
# cross-branch 37 SIRETs: do they have invoices in both branches?
cross = set(ci.siret_n.dropna()) & set(cl.siret_n.dropna())
l_ids = cl[cl.siret_n.isin(cross)][['Code','siret_n']]; i_ids = ci[ci.siret_n.isin(cross)][['id_client','siret_n','newbatch']]
mg = i_ids.merge(l_ids, on='siret_n')
g_all = allinv.groupby(['branch','client_ref']).agg(n=('numero','size'), ht=('montant_ht','sum'), unpaid_ht=('montant_ht', lambda s: 0)).reset_index()
inv2 = allinv.copy(); inv2['unpaid_ht'] = np.where(inv2.unpaid, inv2.montant_ht, 0)
gi = inv2[inv2.branch=='IDF'].groupby('client_ref').agg(n=('numero','size'), ht=('montant_ht','sum'), unpaid_ht=('unpaid_ht','sum'))
gl = inv2[inv2.branch=='Lyon'].groupby('client_ref').agg(n=('numero','size'), ht=('montant_ht','sum'), unpaid_ht=('unpaid_ht','sum'))
mg['idf_n'] = mg.id_client.map(gi.n).fillna(0); mg['idf_ht'] = mg.id_client.map(gi.ht).fillna(0); mg['idf_unpaid'] = mg.id_client.map(gi.unpaid_ht).fillna(0)
mg['ly_n'] = mg.Code.map(gl.n).fillna(0); mg['ly_ht'] = mg.Code.map(gl.ht).fillna(0); mg['ly_unpaid'] = mg.Code.map(gl.unpaid_ht).fillna(0)
print('\nCross-branch duplicate SIRETs:', len(mg), 'both have IDF invoices:', ((mg.idf_n>0)&(mg.ly_n>0)).sum(), 'only IDF invoiced:', ((mg.idf_n>0)&(mg.ly_n==0)).sum(), 'only Lyon invoiced:', ((mg.idf_n==0)&(mg.ly_n>0)).sum(), 'neither:', ((mg.idf_n==0)&(mg.ly_n==0)).sum())
print('Revenue on IDF side of these pairs:', round(mg.idf_ht.sum(),0), 'Lyon side:', round(mg.ly_ht.sum(),0), 'unpaid IDF:', round(mg.idf_unpaid.sum(),0), 'Lyon:', round(mg.ly_unpaid.sum(),0))
print(mg.head(10).to_string())
