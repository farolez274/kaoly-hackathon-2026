import pandas as pd
import numpy as np
from pathlib import Path

pd.set_option('display.width', 200)
pd.set_option('display.max_columns', 50)

BASE = Path('data')
OUT = Path('analysis/out')
OUT.mkdir(parents=True, exist_ok=True)

def rd(path, lyon=False):
    return pd.read_csv(BASE / path, sep=';' if lyon else ',', encoding='utf-8-sig' if lyon else 'utf-8',
                       low_memory=False)

def frnum(s):
    if pd.isna(s):
        return np.nan
    return pd.to_numeric(pd.Series(s).astype(str).str.replace('\u00a0', '', regex=False)
                         .str.replace(' ', '', regex=False).str.replace(',', '.', regex=False), errors='coerce')

files = {}
lyon_flags = {'clients_lyon_ebp.csv': True, 'factures_lyon_ebp.csv': True, 'interventions_lyon.csv': True}
for p in sorted(BASE.rglob('*.csv')):
    rel = p.relative_to(BASE).as_posix()
    is_lyon = p.name in lyon_flags
    df = rd(rel, is_lyon)
    files[rel] = df
    print('\n###', rel, df.shape)
    print('columns:', list(df.columns))
    for c in df.columns:
        s = df[c]
        nun = s.nunique(dropna=True)
        nna = int(s.isna().sum())
        ex = s.dropna().astype(str).head(3).tolist()
        print(f'  {c!r}: dtype={s.dtype} nunique={nun} nulls={nna} ex={ex}')

print('\n=== CONTRATS statut ===')
c = files['contrats/contrats_maintenance.csv']
print(c['statut'].value_counts(dropna=False))
print(c['formule'].value_counts(dropna=False))
print(c['reconduction'].value_counts(dropna=False))
print(c['date_fin'].isna().value_counts())
print(c[['date_debut', 'date_fin', 'dernier_renouvellement']].head(10))

print('\n=== DEVIS statut/origine/objet ===')
d = files['commerce/devis.csv']
for col in ['statut', 'origine', 'objet', 'agence']:
    print(col, d[col].value_counts(dropna=False).to_dict())

print('\n=== INTERVENTIONS IDF ===')
ii = files['interventions/interventions_idf.csv']
for col in ['canal', 'type', 'priorite', 'statut', 'resultat', 'rapport', 'code_panne']:
    print(col, ii[col].value_counts(dropna=False).head(20).to_dict())
print('date ranges', ii['date_demande'].min(), ii['date_demande'].max())
print('intervention_origine nonnull', ii['intervention_origine'].notna().sum())
print('contrat_id null', ii['contrat_id'].isna().sum())

print('\n=== INTERVENTIONS LYON ===')
il = files['interventions/interventions_lyon.csv']
for col in ['Canal', 'Type', 'Prio', 'Etat', 'Résultat']:
    print(col, il[col].value_counts(dropna=False).head(20).to_dict())
print('date ranges', il['Date demande'].min(), il['Date demande'].max())
print('Saisi le range', il['Saisi le'].min(), il['Saisi le'].max())

print('\n=== PLANNIF ===')
pl = files['interventions/interventions_planifiees.csv']
for col in ['agence', 'type', 'priorite', 'statut']:
    print(col, pl[col].value_counts(dropna=False).to_dict())
print('dates', pl['date_prevue'].value_counts().sort_index().to_dict())
print('piece_attendue nonnull', pl['piece_attendue'].notna().sum())

print('\n=== FACTURES IDF ===')
fi = files['finance/factures_idf_sage.csv']
for col in ['nature']:
    print(col, fi[col].value_counts(dropna=False).to_dict())
print('date range', fi['date_facture'].min(), fi['date_facture'].max())
print('unpaid', fi['date_reglement'].isna().sum(), 'of', len(fi))
print('intervention_id nonnull', fi['intervention_id'].notna().sum(), 'contrat_id nonnull', fi['contrat_id'].notna().sum())

print('\n=== FACTURES LYON ===')
fl = files['finance/factures_lyon_ebp.csv']
print('Nature', fl['Nature'].value_counts(dropna=False).to_dict())
print('date range', fl['Date'].min(), fl['Date'].max())
print('Réf. bon nonnull', fl['Réf. bon'].notna().sum(), 'of', len(fl))
print('unpaid', fl['Réglée le'].isna().sum(), 'of', len(fl))

print('\n=== FACTURES IDF sample nature/ids ===')
print(fi[['numero', 'date_facture', 'client_ref', 'nature', 'intervention_id', 'contrat_id', 'montant_ht', 'date_echeance', 'date_reglement', 'nb_relances']].head(10).to_string())
print('\n=== FACTURES LYON sample ===')
print(fl.head(10).to_string())
