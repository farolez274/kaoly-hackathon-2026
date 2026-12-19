# Okyla — le bon technicien, avec la bonne pièce, du premier coup

| | |
|---|---|
| **Application en ligne (sans compte)** | **[https://okyla.vercel.app](https://okyla.vercel.app)** (API : https://bon-parle-api.onrender.com) |
| **Lien de démo (écrans)** | [Accueil](https://okyla.vercel.app) · [Planning](https://okyla.vercel.app/#/planificatrice) · [Technicien](https://okyla.vercel.app/#/technicien) · [Allô Okyla](https://okyla.vercel.app/#/allo) |

Hackathon Kaoly 2026. Brévane est le **client** (froid et cuisine professionnelle, agences Gennevilliers et Vénissieux). Okyla est le produit.

## 1. Problème

Près d'une intervention sur cinq (19 % des dépannages et revisites à Paris) se termine par « pièce à commander » : le technicien repart, puis revient (4 240 revisites/an en Île-de-France, environ 7 200 h de trajet et de site, délai médian pièce → revisite : 4,1 jours). En parallèle, le standard reçoit environ 46 500 appels par an : un sur cinq est un simple « où en est mon intervention ? » (8 764/an, environ 377 h), et le lundi 8-10 h un appel sur trois est perdu.

## 2. Solution : deux systèmes

**Système A : Planning + pièces + déblocage validé par un humain + brief audio technicien**
- Planning des jobs, dont les 43 « en attente de pièce » : pour chacun, où est la pièce (camion du technicien, magasin de l'agence, camion d'un collègue, magasin de l'autre agence, nulle part), avec une proposition de déblocage.
- La planificatrice **valide** ou **refuse avec motif** (enregistré côté API). Rien ne part sans elle.
- Écran Technicien : il choisit son nom, voit ses jobs du jour et écoute son brief (synthèse vocale fr-FR, texte affiché aussi).

**Système B : Allô Okyla, appel client simulé**
- Le client est identifié par son téléphone (Sellsy / EBP).
- L'intention (statut / nouvelle panne / autre) est classée par Claude Haiku, avec **repli par règles** sans clé API ; le mode utilisé est affiché.
- Statut : on renvoie le vrai créneau prévu (jamais d'heure inventée). Nouvelle panne : priorité selon le contrat, pièce probable, technicien proposé, et une demande créée, visible dans le Planning. Autre ou numéro inconnu : transfert à un humain.

**Règle de conception** : l'IA ne choisit jamais un client, une priorité ou une pièce. Ce sont des règles déterministes (`backend/engine/`). En cas de doute, c'est un humain.

## 3. Orchestration IA et architecture

```mermaid
flowchart LR
    H["Humain (équipe + mentor)<br/>choix produit, pivot 14:30,<br/>nom Okyla 15:45, validation"] --> CC
    subgraph Build["Construction (Claude Code)"]
        CC["Claude Opus 5.5 : analyse de 13 mémos + 15 entretiens,<br/>RAPPORT_STRATEGIE, normalisation des données<br/>Claude Sonnet 5.5 : chiffres phase 0, API, front, tests"]
    end
    D[("data/ : 20 fichiers<br/>Sellsy, EBP, Aircall...")] --> B["data_build/build_bundle.py<br/>bundle SQLite"]
    CC --> B
    B --> E["Moteur déterministe<br/>engine/parts · priority · planning"]
    subgraph Run["Exécution en ligne"]
        F["Front Vite + React<br/>(Vercel)"] <--> A["API FastAPI<br/>(Render)"]
        A --> E
        A -- "intention de l'appel" --> HK["Claude Haiku<br/>(repli : règles)"]
    end
    E --> S["Décision proposée"]
    S --> V{"Validation humaine<br/>(planificatrice)"}
    V -- "valide ou refuse avec motif" --> A
    A -- "brief" --> T["Technicien<br/>(synthèse vocale)"]
```

Qui fait quoi (détail : `docs/JOURNAL_IA.md`) : l'humain décide et valide ; Claude Code (Opus puis Sonnet) écrit l'analyse, les scripts de données, l'API et le front, et ses chiffres sont recalculés par des scripts relançables ; Claude Haiku n'intervient qu'à l'exécution, pour classer l'intention d'un appel.

## 4. Chiffres, méthode et limites

Source : `data/` (DuckDB sur les 20 fichiers ; requêtes et résultats dans `data_build/phase0_pivot.py` et `phase0_pivot.out.txt`). Période déc. 2024 – nov. 2026, soit 2 ans (division par 2 pour les chiffres annuels).

| Chiffre | Valeur | Méthode |
|---|---|---|
| Appels/an | 46 557 | lignes Aircall / 2 |
| Durée moyenne (décrochés) | 178 s | moyenne de `duree_s` si décroché |
| Appels « statut » | 8 764/an, environ 377 h/an | motif = suivi_intervention (18,8 % des appels ; 30,2 % ont un motif vide) |
| Appels perdus | lundi 8-10 h : 32,1 % ; reste : 14,0 % ; 6 898/an (toutes files) | décroche = non |
| Perdus SAV sans suite | environ 980/an sans rappel sous 48 h ni intervention sous 30 j ; x 233 € HT (dépannage moyen IDF) = ordre de grandeur de client perdu | proxy |
| Revisites | 4 240/an, 7 244 h/an (3 396 h trajet + 3 848 h site) | IDF, type = revisite, 20,5 % des interventions |
| Délai pièce → revisite | médiane 4,1 j (moyenne 5,4 ; P90 11,1) | 4 011 paires, via intervention_origine |
| 43 jobs en attente de pièce | 15 magasin de l'agence, 8 camion d'un collègue, 7 magasin de l'autre agence, 13 nulle part | croisement stocks magasins et véhicules ; l'écran affiche 29 « peuvent partir » et 14 « à commander » car il réserve le stock : deux jobs ne comptent pas la même dernière pièce |
| Prédiction de famille de pièce | top-1 30,3 %, top-3 63,7 % (référence naïve : 15,8 % / 34,7 %) | train 5 581 lignes, test 1 861 |
| Délai P1 vs engagement | Premium : médiane 14,7 h pour 4 h promises, 63,3 % hors engagement ; Confort 21,9 % ; Essentiel 11,8 % | dépannages IDF, délai demande → intervention |

**Limites honnêtes**
- Pas de GPS des camions : l'optimisation d'itinéraire est une V2.
- Le « client perdu » est un proxy : ordre de grandeur, pas une mesure.
- La prédiction de pièce n'est entraînée que sur Paris.
- Les demandes des dépannages planifiés sont absentes des données : le retard réel y est non calculable ; l'engagement contractuel ne s'applique qu'aux dépannages, pas aux revisites.
- Le disque Render est éphémère : l'état de démo (validations, refus, demandes créées) se perd au redémarrage ; un bouton « Réinitialiser la démo » le remet à zéro.
- Le plan gratuit Render s'endort : le premier appel peut prendre quelques dizaines de secondes.

### Reproduire les chiffres d'appels

`python pitch/calculs_standard.py` (stdlib seule, relit `data/telephonie/appels_aircall.csv`). Sortie réelle :

```
Appels : 93113 sur 2 ans = 46,556 par an
Duree moyenne des appels decroches : 178 s
Appels 'statut' (suivi_intervention) : 8,764 par an, 377 h par an
Appels perdus lundi 8-10 h : 32.1 % (1329/4141)
Appels perdus reste de la semaine : 14.0 % (12466/88972)
Appels perdus par an (toutes files) : 6,898
```

## 5. Démo de 2 minutes (sans compte)

1. Ouvrir https://okyla.vercel.app : accueil, 3 boutons (Planificatrice, Technicien, Allô Okyla).
2. **Allô Okyla** : appeler le **01 99 00 03 48** (client avec visite prévue ; « quand passe votre technicien ? ») : identification, intention « statut », vrai créneau lu à voix haute.
3. Appeler le **06 39 98 94 71** (client Premium ; « le lave-vaisselle ne démarre plus ») : nouvelle panne, priorité Premium, pièce probable, technicien proposé, demande créée.
4. Appeler le **01 99 00 48 04** (numéro absent du fichier clients) : « transféré à un humain ».
5. **Planning** : la demande créée apparaît ; valider un déblocage de pièce ; en refuser un avec motif.
6. **Technicien** : choisir un nom, lire ses jobs du jour, cliquer ▶ « Écouter le brief ».
7. Bouton discret « Réinitialiser la démo » pour repartir de zéro.

## 6. Lancer en local

```bash
pip install -r backend/requirements.txt
python data_build/build_bundle.py          # construit le bundle SQLite depuis data/
cd backend && uvicorn app.main:app         # API
cd frontend && npm i && VITE_API_URL=<url de l'API> npm run dev
```

---
Consignes du hackathon : [`docs/`](./docs/).
