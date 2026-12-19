import pandas as pd, numpy as np
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 80); pd.set_option('display.max_rows', 120)

def rd(p, lyon=False):
    return pd.read_csv('data/' + p, sep=';' if lyon else ',', encoding='utf-8-sig' if lyon else 'utf-8', low_memory=False)

ci = rd('crm/clients_idf_sellsy.csv'); cl = rd('crm/clients_lyon_ebp.csv', True)
allinv = pd.read_pickle('analysis/out/allinv.pkl')
print('IDF CRM', ci.shape, 'cols', list(ci.columns))
print('Lyon CRM', cl.shape, 'cols', list(cl.columns))
print('\nIDF sample:\n', ci.head(5).to_string())
print('\nLyon sample:\n', cl.head(5).to_string())
print('\nIDF statut:', ci['statut'].value_counts(dropna=False).to_dict())
print('Lyon Actif:', cl['Actif'].value_counts(dropna=False).to_dict())
print('IDF siret null', ci['siret'].isna().sum(), 'sample', ci['siret'].dropna().astype(str).head(5).tolist())
print('Lyon Siret null', cl['Siret'].isna().sum(), 'sample', cl['Siret'].dropna().astype(str).head(5).tolist())
print('IDF empty mail/phone:', (ci['email'].isna() | (ci['email'].astype(str).str.strip()=='')).sum(), (ci['telephone'].isna()).sum())
print('Lyon phone null:', cl['Tél'].isna().sum(), 'catégorie:', cl['Catégorie'].value_counts(dropna=False).head(10).to_dict())
print('IDF segment:', ci['segment'].value_counts(dropna=False).to_dict())
print('IDF top enseignes:', ci['enseigne_groupe'].value_counts(dropna=False).head(15).to_dict())
print('IDF account per chain stats:', ci.dropna(subset=['enseigne_groupe']).groupby('enseigne_groupe')['id_client'].nunique().sort_values(ascending=False).head(15).to_dict())
print('IDF chain accounts count >=2:', (ci.dropna(subset=['enseigne_groupe']).groupby('enseigne_groupe')['id_client'].nunique()>=2).sum(), 'of chains', ci['enseigne_groupe'].nunique())
print('IDF rows in chains >=2:', ci.dropna(subset=['enseigne_groupe']).groupby('enseigne_groupe')['id_client'].transform('nunique').ge(2).sum(), 'rows with chain', ci['enseigne_groupe'].notna().sum())

def norm_siret(s):
    return s.astype(str).str.replace(' ', '', regex=False).str.replace('\u00a0', '', regex=False).str.strip().replace({'nan': np.nan, '': np.nan})

ci['siret_n'] = norm_siret(ci['siret']); cl['siret_n'] = norm_siret(cl['Siret'])
print('\nIDF unique siret', ci.siret_n.nunique(), 'dup rows', ci.siret_n.duplicated().sum(), 'duplicated groups', ci.dropna(subset=['siret_n']).groupby('siret_n').filter(lambda x: len(x)>1).siret_n.nunique())
print('Lyon unique siret', cl.siret_n.nunique(), 'dup rows', cl.siret_n.duplicated().sum(), 'duplicated groups', cl.dropna(subset=['siret_n']).groupby('siret_n').filter(lambda x: len(x)>1).siret_n.nunique())
print('Lyon SIRET format lengths:', cl.siret_n.dropna().str.len().value_counts().to_dict())
print('IDF SIRET format lengths:', ci.siret_n.dropna().str.len().value_counts().to_dict())
dups_i = ci[ci.siret_n.notna() & ci.siret_n.duplicated(keep=False)].sort_values('siret_n')
print('\nIDF duplicate SIRET sample:\n', dups_i[['id_client', 'raison_sociale', 'enseigne_groupe', 'ville', 'siret_n', 'statut', 'date_creation']].head(30).to_string())
dups_l = cl[cl.siret_n.notna() & cl.siret_n.duplicated(keep=False)].sort_values('siret_n')
print('\nLyon duplicate SIRET sample:\n', dups_l[['Code', 'Nom', 'Ville', 'siret_n', 'Actif', 'Date création']].head(30).to_string())
print('\nDuplicate SIRET group sizes IDF:', dups_i.groupby('siret_n').size().value_counts().to_dict() if len(dups_i) else {})
print('Duplicate SIRET group sizes Lyon:', dups_l.groupby('siret_n').size().value_counts().to_dict() if len(dups_l) else {})

# exact duplicate names
ci['name_n'] = ci['raison_sociale'].astype(str).str.upper().str.replace(r'[^A-Z0-9]', '', regex=True)
cl['name_n'] = cl['Nom'].astype(str).str.upper().str.replace(r'[^A-Z0-9]', '', regex=True)
print('\nIDF duplicate normalized names groups:', ci[ci.name_n.duplicated(keep=False)].name_n.nunique(), 'rows', ci.name_n.duplicated(keep=False).sum())
print('Lyon duplicate normalized names groups:', cl[cl.name_n.duplicated(keep=False)].name_n.nunique(), 'rows', cl.name_n.duplicated(keep=False).sum())
print('IDF empty normalized name:', (ci.name_n=='').sum(), 'Lyon:', (cl.name_n=='').sum())

# cross-branch duplicates by SIRET and by name
inter = set(ci.siret_n.dropna()) & set(cl.siret_n.dropna())
print('\nCross-branch duplicate SIRETs:', len(inter), 'IDF accounts in them', ci[ci.siret_n.isin(inter)].shape[0], 'Lyon accounts', cl[cl.siret_n.isin(inter)].shape[0])
if inter:
    ex = list(inter)
    print(pd.concat([ci[ci.siret_n.isin(ex)][['id_client', 'raison_sociale', 'siret_n', 'ville']], cl[cl.siret_n.isin(ex)][['Code', 'Nom', 'siret_n', 'Ville']].rename(columns={'Code': 'id_client', 'Nom': 'raison_sociale', 'Ville': 'ville'})]).sort_values('siret_n').head(20).to_string())
inter_n = set(ci.name_n.dropna()) & set(cl.name_n.dropna()) - {''}
print('Cross-branch identical names:', len(inter_n))
print('Cross-branch names examples:', list(inter_n)[:15])

# CRM coverage of invoices / invoices missing CRM
inv_client_i = set(allinv.loc[allinv.branch=='IDF', 'client_ref'].dropna()); inv_client_l = set(allinv.loc[allinv.branch=='Lyon', 'client_ref'].dropna())
print('\nIDF invoice clients not in IDF CRM:', len(inv_client_i - set(ci.id_client)), 'Lyon invoice clients not in Lyon CRM:', len(inv_client_l - set(cl.Code)))
print('IDF CRM clients with >=1 invoice:', ci.id_client.isin(inv_client_i).sum(), 'of', len(ci), 'Lyon CRM clients with >=1 invoice:', cl.Code.isin(inv_client_l).sum(), 'of', len(cl))
# accounts without any invoice or visits
print('IDF CRM clients active but no invoice:', ((ci.statut=='actif') & (~ci.id_client.isin(inv_client_i))).sum())
print('Lyon CRM Active=Oui and no invoice:', ((cl.Actif=='Oui') & (~cl.Code.isin(inv_client_l))).sum())

# Revenue per duplicate SIRET accounts (fragmented accounts)
inv_by_i = allinv[allinv.branch=='IDF'].groupby('client_ref')['montant_ht'].sum()
inv_by_l = allinv[allinv.branch=='Lyon'].groupby('client_ref')['montant_ht'].sum()
def siret_rev(df, idcol, inv):
    d = df.copy(); d['rev'] = d[idcol].map(inv).fillna(0)
    g = d[d.siret_n.notna()].groupby('siret_n').agg(accounts=(idcol, 'nunique'), rev=('rev', 'sum'))
    return g[g.accounts>1]
gi = siret_rev(ci, 'id_client', inv_by_i); gl = siret_rev(cl, 'Code', inv_by_l)
print('\nIDF duplicate SIRET groups >1 acct:', len(gi), 'total accounts', gi.accounts.sum(), 'cumulative revenue HT', round(gi.rev.sum(), 0))
print('Lyon duplicate SIRET groups >1 acct:', len(gl), 'total accounts', gl.accounts.sum(), 'cumulative revenue HT', round(gl.rev.sum(), 0))
# combined cross-branch SIRET groups
combo = pd.concat([ci.assign(branch='IDF', id=ci.id_client)[['branch','id','siret_n']], cl.assign(branch='Lyon', id=cl.Code)[['branch','id','siret_n']]])
combo = combo.dropna(subset=['siret_n'])
cg = combo.groupby('siret_n').agg(accounts=('id','size'), branches=('branch','nunique'))
print('Combined SIRETs present multiple times:', (cg.accounts>1).sum(), 'across branches:', (cg.branches>1).sum())
# customer master: one-off small clients? count invoices per client
inv_per_client = allinv.groupby(['branch','client_ref']).agg(n=('numero','size'), ht=('montant_ht','sum'))
print('\nClients by invoice count: 1 invoice', (inv_per_client.n==1).sum(), '2-5', ((inv_per_client.n>=2)&(inv_per_client.n<=5)).sum(), '>5', (inv_per_client.n>5).sum(), 'total', len(inv_per_client))
print('Share of revenue from clients with >5 invoices:', round(inv_per_client.loc[inv_per_client.n>5,'ht'].sum()/inv_per_client.ht.sum(), 3))
# inactive CRM accounts with invoices in last 12m
last_inv = allinv.groupby(['branch','client_ref'])['date_facture'].max()
ci_idx = ci.set_index('id_client'); cl_idx = cl.set_index('Code')
ci_idx['last_inv'] = last_inv.loc['IDF']; cl_idx['last_inv'] = last_inv.loc['Lyon']
print('IDF CRM inactive (statut != actif) with invoice since 2025-12-01:', ((ci_idx.statut!='actif') & (ci_idx.last_inv>='2025-12-01')).sum())
print('Lyon CRM Actif=Non with invoice since 2025-12-01:', ((cl_idx.Actif!='Oui') & (cl_idx.last_inv>='2025-12-01')).sum())
print('IDF statut counts:', ci.statut.value_counts(dropna=False).to_dict(), 'Lyon actif:', cl.Actif.value_counts(dropna=False).to_dict())
# created dates
ci['date_creation'] = pd.to_datetime(ci['date_creation'], errors='coerce'); cl['Date création'] = pd.to_datetime(cl['Date création'], dayfirst=True, format='mixed', errors='coerce')
print('IDF created range:', ci.date_creation.min(), ci.date_creation.max(), 'Lyon:', cl['Date création'].min(), cl['Date création'].max())
# SIRET invalid? length not 14
print('IDF accounts with SIRET not 14 digits:', (ci.siret_n.dropna().str.len()!=14).sum(), 'Lyon:', (cl.siret_n.dropna().str.len()!=14).sum())
print('Lyon encours sample:', cl['Encours autorisé'].dropna().head(5).tolist(), 'missing', cl['Encours autorisé'].isna().sum())
