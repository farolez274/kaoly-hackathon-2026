# Journal IA — qui a fait quoi

Journal honnête de l'usage de l'IA sur le projet. Sert de source au diagramme Mermaid du README.

| Heure | Agent / modèle | Rôle | Ce qui a été produit | Vérification humaine / automatique |
|---|---|---|---|---|
| matin | Claude Code (Claude Opus 5.5) | Analyse stratégique | Lecture des 13 mémos et 15 entretiens, exploration DuckDB des 20 fichiers, `RAPPORT_STRATEGIE.md` (7 concepts notés, choix « Bon Parlé ») | Relu par l'équipe ; chiffres recalculés en phase 0 |
| phase 0 | Claude Code (Claude Opus 5.5) | Dev principal | `data_build/normalize.py`, `lyon_billing.py`, `verif_phase0.py` (+ sortie `verif_phase0.out.txt`) ; squelette FastAPI `/health`, `/api/bonjour` ; front Vite + React + Tailwind | Scripts relancés de bout en bout sur `data/` ; 2 écarts avec le rapport signalés (contrats 65 vs 62 ; garanties : borne des 60 jours) |
