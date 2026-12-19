import pandas as pd
from pathlib import Path

base = Path('data')
files = [
    'rh/salaries.csv', 'contrats/contrats_maintenance.csv', 'parc/parc_equipements.csv',
    'interventions/interventions_idf.csv', 'interventions/interventions_lyon.csv',
    'interventions/interventions_planifiees.csv', 'interventions/pieces_utilisees.csv',
    'finance/factures_idf_sage.csv', 'finance/factures_lyon_ebp.csv', 'commerce/devis.csv',
    'stock/catalogue_pieces.csv', 'stock/stock_magasins.csv', 'stock/stock_vehicules.csv',
    'stock/garanties_constructeur.csv', 'crm/clients_idf_sellsy.csv', 'crm/clients_lyon_ebp.csv',
]
lyon = {'interventions/interventions_lyon.csv', 'finance/factures_lyon_ebp.csv', 'crm/clients_lyon_ebp.csv'}
for f in files:
    sep = ';' if f in lyon else ','
    enc = 'utf-8-sig' if sep == ';' else 'utf-8'
    df = pd.read_csv(base / f, sep=sep, encoding=enc, nrows=5)
    print('\n==', f, '==')
    print(df.columns.tolist())
    print(df.head(3).to_string())
