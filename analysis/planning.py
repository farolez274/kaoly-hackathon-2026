import pandas as pd, numpy as np
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 80); pd.set_option('display.max_rows', 200)
def rd(p, lyon=False):
    return pd.read_csv('data/' + p, sep=';' if lyon else ',', encoding='utf-8-sig' if lyon else 'utf-8', low_memory=False)

pl = pd.read_csv('data/interventions/interventions_planifiees.csv', low_memory=False)
pr = pd.read_csv('data/rh/planning_techniciens.csv', low_memory=False)
sal = rd('rh/salaries.csv')
pr['date'] = pd.to_datetime(pr['date'], errors='coerce')
print('=== PLANNED JOBS DEC 1-5 ===')
print(pl.shape, list(pl.columns))
print(pl.head(5).to_string())
for c in ['agence', 'type', 'priorite', 'statut', 'date_prevue', 'creneau_prevu', 'technicien']:
    print(c, pl[c].value_counts(dropna=False).head(15).to_dict() if c != 'technicien' else f"{pl[c].nunique()} unique, nulls {pl[c].isna().sum()}")
print('\nstatus by agence:\n', pd.crosstab(pl.agence, pl.statut, margins=True))
print('\ntype by agence:\n', pd.crosstab(pl.agence, pl.type, margins=True))
print('\npriority by agence:\n', pd.crosstab(pl.agence, pl.priorite, margins=True))
print('\ndate by agence:\n', pd.crosstab(pl.date_prevue, pl.agence, margins=True))
print('\nstatut by date:\n', pd.crosstab(pl.date_prevue, pl.statut, margins=True))
print('\nwaiting part: piece_attendue nonnull', pl.piece_attendue.notna().sum(), 'distinct parts', pl.piece_attendue.nunique())
print(pl.loc[pl.piece_attendue.notna(), 'piece_attendue'].value_counts().head(20).to_dict())
print('top waiting parts as % of all waiting', round(pl.loc[pl.piece_attendue.notna(), 'piece_attendue'].value_counts(normalize=True).head(10).mean(),3))
print('en_attente_piece by agence:', pl[pl.statut=='en_attente_piece'].agence.value_counts().to_dict())
print('notes sample:'); print(pl[['planif_id','agence','date_prevue','type','statut','piece_attendue','notes_dispatch']].head(15).to_string())
print('\nmissing assigned technician:', pl.technicien.isna().sum(), 'by statut:', pl[pl.technicien.isna()].statut.value_counts().to_dict())
print('distinct techs assigned:', pl.technicien.nunique(), 'jobs per tech:', pl.technicien.value_counts().describe().round(1).to_dict())
print('\nreturns linked origine nonnull:', pl.intervention_origine.notna().sum(), 'revisite:', (pl.type=='revisite').sum())
# contract link for planned jobs
parc = rd('parc/parc_equipements.csv'); cc = rd('contrats/contrats_maintenance.csv')
pmap = parc.set_index('equipement_id')['contrat_id']
pl['contrat_id'] = pl.equipement_id.map(pmap)
print('planned jobs with equipment contract:', pl.contrat_id.notna().sum(), 'of', len(pl), 'by agence:', pl.groupby('agence')['contrat_id'].apply(lambda s: s.notna().sum()).to_dict())
print('equipment found in parc:', pl.equipement_id.isin(parc.equipement_id).sum(), 'of', pl.equipement_id.notna().sum())

print('\n\n=== TECHNICIAN ROSTER ===')
print(pr.shape, 'date range', pr.date.min(), pr.date.max(), 'techs', pr.matricule.nunique(), 'statut', pr.statut.value_counts(dropna=False).to_dict())
print('astreinte:', pr.astreinte.value_counts(dropna=False).to_dict())
act = sal[sal.date_sortie.isna() & sal.poste.str.contains('technicien|chef', case=False, na=False)]
print('active techs in salaries:', len(act), 'present in roster since 2026-11:', pr.loc[pr.date>='2026-11-01','matricule'].nunique())
pr_recent = pr[pr.date >= '2026-11-01']
print('Nov 2026 roster rows', len(pr_recent), 'techs', pr_recent.matricule.nunique(), 'statut:', pr_recent.statut.value_counts().to_dict())
print('\nroster Dec 1-5 2026:')
dec = pr[(pr.date >= '2026-12-01') & (pr.date <= '2026-12-05')]
print('rows', len(dec), 'techs', dec.matricule.nunique(), 'by date/statut:\n', pd.crosstab(dec.date.dt.strftime('%Y-%m-%d'), dec.statut, margins=True))
print('techs available (travail) per day:', dec[dec.statut=='travail'].groupby('date').size().to_dict())
print('astreinte per day:', dec[dec.astreinte=='oui'].groupby('date').size().to_dict())
# planned jobs per day vs available techs per day
avail = dec[dec.statut=='travail'].groupby(dec.date.dt.strftime('%Y-%m-%d')).size()
jobs = pl.groupby('date_prevue').size()
print('\njobs per day vs techs available:'); print(pd.DataFrame({'jobs': jobs, 'techs_available': avail}).assign(jobs_per_tech=lambda x: (x.jobs/x.techs_available).round(2)).to_string())
# utilization: on average how many techs travail per weekday in Nov 2026 vs jobs (we don't have jobs per day Nov)
pr_nov = pr[pr.date>='2026-11-01']
print('\nNov 2026 daily statut mix:', (pr_nov.groupby('statut').size()/pr_nov.date.nunique()).round(1).to_dict())
print('Tech status totals in Nov 2026:', pr_nov.statut.value_counts().to_dict())
# absences rate by month
pr['month'] = pr.date.dt.to_period('M')
m = pr.groupby(['month','statut']).size().unstack(fill_value=0)
m['abs_rate'] = ((m.get('conge',0)+m.get('maladie',0)+m.get('formation',0))/m.sum(axis=1)).round(3)
print('\nAbsence/conge/maladie/formation share by month (last 12):'); print(m.tail(12).to_string())
# roster per tech avg days travail
print('\nRoster days per tech (last 12m): travail median', pr[pr.date>='2025-12-01'].groupby(['matricule','statut']).size().unstack(fill_value=0).get('travail', pd.Series(dtype=float)).median())
# Planned jobs requiring part: top waiting part values list
print('\nPlanned jobs en_attente_piece by branch & top parts:')
print(pl[pl.statut=='en_attente_piece'].groupby(['agence', 'piece_attendue']).size().sort_values(ascending=False).head(15).to_string())
# note tags
print('\nnotes_dispatch keyword counts:')
txt = pl.notes_dispatch.fillna('').str.lower()
for k, pat in {'piece': r'pi.ce|attend|commande|stock|rupture', 'client_absent': r'absent|ferm|personne', 'urgent': r'urgent|p1|critique', 'contrat': r'contrat|garantie', 'replanif': r'replanif|report'}.items():
    print(k, int(txt.str.contains(pat, regex=True).sum()))
