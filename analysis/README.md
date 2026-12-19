# Analyses exploratoires (preuves de calcul sur les vraies données)
Scripts pandas qui lisent `data/` et affichent leurs résultats : planning, téléphonie (Aircall), messagerie, revisites, garanties, profil des fichiers.
Lancer depuis la racine du repo : `pip install pandas numpy duckdb` puis `python analysis/planning.py` (idem `aircall.py`, `messagerie.py`, `core.py`, `profile.py`).
`repeats.py` et `warranty*.py` lisent des caches `analysis/out/*.pkl` : les générer d'abord avec `python archive/bon-parle/analysis/billing.py`.
Les indicateurs du pivot sont dans `data_build/phase0_pivot.py` (`python data_build/normalize.py` puis ce script). Les scripts de facturation de l'ancien concept sont dans `archive/bon-parle/`.
