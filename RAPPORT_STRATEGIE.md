# Rapport stratégique — Kaoly Hackathon 2026 · Brévane Froid & Cuisine

> Équipe : Charles (Technical Lead) · Leopold (Product / AI / Research)
> Date : 19 décembre 2026 — Phase d'analyse (aucun code produit, aucun fichier projet modifié hormis ce rapport)
> Données analysées : data room complète (20 exports CSV/JSONL, 13 mémos, 15 entretiens), normalisée Paris + Lyon dans une base DuckDB locale.

---

## Sommaire

1. [Résumé exécutif](#1-résumé-exécutif)
2. [Diagnostic métier](#2-diagnostic-métier)
3. [Découvertes dans les données](#3-découvertes-dans-les-données)
4. [Opportunités produit](#4-opportunités-produit)
5. [Classement final](#5-classement-final)
6. [Recommandation](#6-recommandation)
7. [MVP proposé](#7-mvp-proposé)
8. [Architecture prévisionnelle](#8-architecture-prévisionnelle)
9. [Organisation de l'équipe](#9-organisation-de-léquipe)
10. [Plan d'exécution](#10-plan-dexécution)
11. [Risques](#11-risques)
12. [Démonstration](#12-démonstration)
13. [Questions à trancher](#13-questions-à-trancher)
- [Annexe A — Méthodologie et limites](#annexe-a--méthodologie-et-limites)
- [Annexe B — Interviews vs données : tableau de vérité](#annexe-b--interviews-vs-données--tableau-de-vérité)
- [Annexe C — Modèle économique pour Marion](#annexe-c--modèle-économique-pour-marion)
- [Annexe D — Contraintes de soumission](#annexe-d--contraintes-de-soumission)

---

## 1. Résumé exécutif

### Le challenge
Brévane Froid & Cuisine (150 salariés, 14,2 M€ de CA, −410 k€ en 2025, −660 k€ prévus en 2026) est en **procédure de sauvegarde depuis le 14 octobre 2026**. Contraintes : **aucune embauche, aucun licenciement, aucun investissement > 10 k€** sans l'administratrice judiciaire. Le plan de sauvegarde (avant le 30 juin 2027) doit montrer **≈ 1 M€/an de résultat en plus** et du cash **dès le premier semestre**.

La présidente pose trois questions explicites (CODIR du 19/11/2026) :
1. Où perd-on de l'argent, **chiffré** ?
2. Que peut-on changer **dès janvier sans embaucher** ?
3. L'IA peut-elle **absorber la charge du SAV et de l'ADV** (les deux recrutements refusés par le tribunal) ?

### Ce que montrent les données
**Brévane ne perd pas d'argent sur le terrain, elle le perd entre le camion et la facture** :
- des interventions jamais facturées (~215 k€/an) ;
- des clients sous contrat facturés à tort à Lyon (litiges, ~60 k€/an) ;
- des contrats perdus faute d'envoi de la proposition de renouvellement (~117 k€/an de récurrent perdu chaque année) ;
- des garanties constructeur non réclamées (70 % ratées) ;
- 1 dépannage sur 3 qui nécessite un retour (~9 700 h-technicien/an).

Plusieurs affirmations des interviews sont **contredites par les données** (taux de résolution au 1er passage, « Lyon a moitié moins de retours », « on facture tout »).

### Recommandation en une phrase
Construire **« Bon Parlé »** : le technicien dicte son compte rendu en français depuis son téléphone ; l'IA reconnaît client et équipement ; un **moteur de règles déterministe** (conditions contrats + grille tarifaire + garanties + F-gaz) produit la **facture juste** et déclenche les actions (réclamation garantie, demande de devis, registre fluides) dans une **file d'actions back-office** qui montre aussi ce qui est **encore récupérable aujourd'hui**.

Le fondement est une **expérience naturelle dans les données de Brévane elle-même** : à Paris, le passage du papier à l'app a fait chuter les interventions non facturées de 10,6 % à 3,5 % et le délai de facturation de J+16 à J+2. Lyon est toujours au papier faute de 8,4 k€/an de licences refusées. Bon Parlé apporte cet effet à Lyon sans licence, sans intégration EBP, sans formation, sans embauche.

---

## 2. Diagnostic métier

Classement par **impact × certitude** (montants annualisés, ordres de grandeur ; méthode en annexe A).

| # | Problème | Valeur estimée / an | Certitude | Sources croisées |
|---|---|---|---|---|
| 1 | Interventions facturables jamais facturées (Paris + Lyon) | ~215 k€ | Élevée | CSV interventions/factures, note DAF, présidente |
| 2 | Contrats « reconduction expresse » perdus sans proposition envoyée | ~117 k€ de CA récurrent perdu/an (234 k€ sur 24 mois) | Élevée | contrats, boîte contrats@, conditions 2026 |
| 3 | Clients sous contrat facturés à tort à Lyon (litiges) | ~60 k€ + confiance client | Moyenne-élevée | factures Lyon, Teams #lyon, planificatrice Lyon, DAF, directeur Lyon |
| 4 | Revisites (1 dépannage sur 3) — déplacement retour jamais facturable | ~9 700 h-tech/an (≈ 5 600 retours × 104 min) | Élevée | interventions, kit 2019, stock véhicules, technicien senior |
| 5 | Contrôles d'étanchéité obligatoires jamais proposés (hors contrat) | jusqu'à 529 k€ (prix catalogue, conversion inconnue) | Moyenne | parc, mémo fluides, QHSE |
| 6 | Créances échues non recouvrées | 1,9 M€ TTC (cash one-shot) | Élevée | factures, note DAF, chargée de recouvrement |
| 7 | Garanties constructeur non réclamées | ~20 k€ | Élevée | pièces, parc, garanties, acheteuse |
| 8 | Devis envoyés tardivement → acceptation en baisse | 41 % → 26 % | Moyenne (corrélation) | devis, ADV, commercial, CODIR sept. |
| 9 | SLA contractuels ignorés au dispatch | Risque de churn Premium/Confort | Élevée | interventions, contrats, CODIR sept. |
| 10 | Saturation téléphonique (lundi matin) | 1 appel sur 3 perdu lundi 8-10 h | Élevée | Aircall, responsable SAV |

**Lecture transversale :** les problèmes 1, 2, 3, 7 sont tous des **ruptures d'information entre le terrain et le back-office** (bon papier, règles de contrat non visibles à Lyon, personne ne repère la garantie, personne ne déclenche le renouvellement). C'est exactement ce qu'un système « capture terrain + règles + actions » résout.

---

## 3. Découvertes dans les données

Chaque découverte indique : fichiers, champs, observation, exemples, limites, intérêt métier.

### D1 — « Je suis sûre qu'on facture tout » (présidente) : faux

- **Fichiers :** `interventions/interventions_idf.csv`, `interventions/interventions_lyon.csv`, `finance/factures_idf_sage.csv`, `finance/factures_lyon_ebp.csv`, `contrats/contrats_maintenance.csv`, `interventions/pieces_utilisees.csv`, `stock/catalogue_pieces.csv`, `documents/conditions_contrats_2026.md`, `documents/grille_tarifaire_2026.md`.
- **Champs :** `intervention_id`, `rapport` (papier/app), `contrat_id`, `statut`, `resultat`, `duree_sur_site_min` / `Durée`, factures `intervention_id` / `Réf. bon`, `montant_ht`.
- **Méthode :** reconstitution de la facture attendue de chaque intervention à partir des conditions contrats et de la grille (déplacement 79/69 €, main-d'œuvre 92/86 €/h à la demi-heure entamée avec 1 h minimum, pièces au prix catalogue, retour sans déplacement, client absent hors contrat = déplacement, Essentiel = MO + pièces, Confort = pièces, Premium = rien).
- **Observations Paris (hors contrat, terminées / client absent) :**

| Rapport | Interventions | Non facturées | Taux | Délai médian de facturation |
|---|---:|---:|---:|---:|
| Papier (avant 02/06/2025) | 5 371 | 571 | **10,6 %** | **J+16** |
| App (depuis 02/06/2025) | 20 486 | 715 | **3,5 %** | **J+2** |

- **Observations Lyon (100 % papier) :** ~1 010 interventions facturables non facturées sur 24 mois ≈ **202 k€** (≈ 11 % des facturables), délai médian **J+15**. Le phénomène s'aggrave : 25 cas au T4 2024 → 208 cas au T4 2026.
- **Contrôle Paris (vérification du moteur de règles) :** à Paris, la facturation des clients sous contrat respecte les règles : Essentiel facturé à 97,6 %, Confort avec pièces à 95,6 %, Confort sans pièces 0 %, Premium 0 %. → Les règles sont bien comprises et reproductibles.
- **Particularité :** 1 721 factures Lyon « INTERVENTION » n'ont **aucune référence de bon** ; rapprochées par client + date (0–60 j) : 1 719 appariées.
- **Limites :** à Lyon, la couverture contrat est déduite du client (pas de l'équipement, car `Matériel` est souvent en texte libre). Les montants « attendus » sont reconstitués par la grille. Une partie des non-facturés de novembre 2026 peut simplement être en attente de facturation normale.
- **Intérêt métier :** c'est la fuite la plus directement convertible en cash, et l'expérience naturelle Paris prouve qu'une capture numérique la réduit des deux tiers.

### D2 — Clients sous contrat facturés à tort à Lyon

- **Fichiers :** `factures_lyon_ebp.csv`, `interventions_lyon.csv`, `contrats_maintenance.csv`, `messagerie/teams.jsonl`.
- **Observation :** **644 interventions** facturées alors qu'elles n'auraient pas dû l'être (~**123 k€** sur 24 mois), principalement des **dépannages Confort (268) et Premium (122)** et des retours chez des clients Essentiel/Confort/Premium (141). Sur les 6 derniers mois : 172 cas, 31,5 k€.
- **Preuve qualitative :** dans Teams `#lyon`, le message *« on facture le déplacement aux clients Confort ou pas ? j'ai un doute »* apparaît **76 fois**.
- **Concordance interviews :** planificatrice Lyon (« on facture parfois le déplacement à des clients Confort et ils se plaignent »), DAF (« litiges de clients sous contrat facturés par erreur »), directeur Lyon (« litiges de facturation contrats, 2 h/semaine »), chargée de recouvrement (« litige "je suis sous contrat", 30 min par litige »).
- **Cause probable :** les contrats sont gérés par Paris ; EBP à Lyon « ne dit pas toujours » si le client est sous contrat.
- **Limites :** couverture contrat déterminée par client et non par équipement → une partie peut concerner des équipements non couverts.
- **Intérêt métier :** litiges = retards de paiement, temps du DAF / recouvrement / directeur, et risque de non-renouvellement.

### D3 — La reconduction expresse est cassée : la proposition n'est souvent jamais envoyée

- **Fichiers :** `contrats_maintenance.csv` (`reconduction`, `statut`, `date_fin`, `dernier_renouvellement`), `messagerie/courriels.jsonl` (boîte `contrats@`, objets « Renouvellement de votre contrat CT-… »).
- **Contexte :** depuis le 01/01/2023, les contrats sont en **reconduction expresse** : ils s'arrêtent si le client ne signe pas. Le responsable contrats doit envoyer la proposition au moins un mois avant.
- **Observation (événements d'échéance dans la fenêtre 12/2024–11/2026) :**

| Proposition | Perdus | Renouvelés | Taux de perte | Valeur perdue |
|---|---:|---:|---:|---:|
| **Aucune proposition** | 169 | 35 | **83 %** | **234 k€/an** |
| Envoyée ≥ 30 j avant | 21 | 54 | 28 % | 29 k€/an |
| Envoyée en retard (< 30 j) | 29 | 75 | 28 % | 40 k€/an |

- **Comparaison :** les contrats tacites (avant 2023) n'ont qu'environ 12 % de résiliations. Pour les cohortes expresses : 2023 → 91/142 perdus ; 2024 → 85/145.
- **Les clients perdus restent clients :** 223 contrats perdus, **1 201 appels** de ces clients après l'échéance, 778 interventions → liste de reconquête évidente.
- **Maintenant :** **62 contrats expresses arrivent à échéance entre décembre 2026 et février 2027 sans aucune proposition envoyée (≈ 80 k€/an)**.
- **Limites :** corrélation (on ne peut pas exclure que certains clients seraient partis de toute façon), mais l'écart 83 % vs 28 % est massif.
- **Intérêt métier :** action la plus simple et la plus rentable du dossier : envoyer la proposition. Automatisable à 100 %.

### D4 — Résolution au premier passage : les chiffres annoncés sont faux

- **Fichiers :** `interventions_idf.csv`, `interventions_lyon.csv`, `stock/stock_vehicules.csv`, `documents/kit_vehicule_2019.md`, `messagerie/teams.jsonl`.
- **Observations :**

| Affirmation | Source | Réalité |
|---|---|---|
| « 9 pannes sur 10 au premier passage » | Planificateur IDF | **68,9 %** (IDF) |
| « 80 %, un peu moins l'été » | Directeur des opérations | **68-69 %**, pas d'effet saison marqué |
| « 1 dépannage sur 5 nécessite un retour » | CODIR septembre | **~1 sur 3** (ratio revisites/dépannages = 0,34) |
| « Moitié moins de revisites que Paris » | Directeur Lyon | **Identique** (0,34 Paris, 0,34 Lyon) |

- 24,5 % des dépannages finissent en « pièce à commander », 4,9 % en « non résolu ».
- **Pièces manquantes** (extraites des comptes rendus, 8 467 cas) : régulateurs/cartes électroniques (1 705), électrovannes (1 370), compresseurs (1 124), pompes de vidange (1 085), ventilateurs EC (607)… Les familles REGUL, ELECV, COMP, POMPE, VCOND **ne sont pas dans le kit 2019** et sont **toujours prises au magasin** (0 sortie véhicule).
- **Stock véhicules :** 62 % de la cible du kit en quantité ; 59 % des lignes sous la cible ; 25 % des lignes à zéro.
- **Teams `#magasin` :** « encore pas de [pièce] dans le camion… » (672), « qui a du [pièce] ? » (588), « [pièce] dispo au magasin ? sinon cde » (656).
- **Coût :** une revisite = 48 min de trajet + 56 min sur site en moyenne ; ~5 600 revisites/an ≈ **9 700 h-technicien/an** ; le déplacement retour n'est jamais refacturable.
- **Signal prédictif (pour un éventuel « kit pré-visite ») :** la marque de la pièce correspond à la marque de l'équipement dans 86 % des cas ; le type d'équipement donne la famille de pièce top-1 dans 30 à 85 % des cas (machine à glaçons → électrovanne 51 %, hotte → moteur 85 %).
- **Intérêt métier :** capacité libérée sans embauche (≈ 5 ETP-technicien/an de trajets et retours).

### D5 — Planning live du 1er au 5 décembre : des pièces « attendues » sont déjà là

- **Fichiers :** `interventions/interventions_planifiees.csv` (190 lignes), `stock/stock_magasins.csv`, `stock/stock_vehicules.csv`, `rh/salaries.csv`, `rh/planning_techniciens.csv`.
- **Observation :** sur **43 interventions en statut « en attente pièce »**, **30 ont la pièce disponible quelque part** :

| Où est la pièce | Nb | Priorités |
|---|---:|---|
| Dans le **magasin de leur propre agence** | 15 | dont 5 P1 |
| Dans le **camion d'un collègue** de la même agence | 8 | dont 4 P1 |
| Dans le magasin de **l'autre agence** | 7 | dont 2 P1 |
| Nulle part | 13 | — |

- Exemples anonymisés : un retour P1 Paris attend un ventilateur Kalda alors que 13 sont au magasin de Gennevilliers ; un retour Lyon attend un compresseur Inoxa présent en 14 exemplaires à Gennevilliers et dans 2 camions.
- Délai historique pièce → revisite : médiane 4 jours.
- Aucun technicien planifié en congé/maladie ni hors de son site (contrôle OK).
- **Limites :** date exacte du snapshot de stock non précisée (supposée ≈ 1er décembre).
- **Interview :** planificateur IDF « Je ne sais jamais quand la pièce arrive. Le magasin me le dit sur Teams, ou pas. »

### D6 — Les SLA contractuels sont ignorés au dispatch

- **Fichiers :** `interventions_idf.csv` (`date_demande`, `debut_intervention`, `priorite`, `contrat_id`), `contrats_maintenance.csv`, `conditions_contrats_2026.md`.
- **Observation (délai demande → intervention, dépannages terminés) :**

| Formule | P1 médiane | P1 p90 | Engagement contractuel |
|---|---:|---:|---|
| Premium | **14,3 h** | 125 h | **4 h (P1)** |
| Confort | 16,9 h | 113 h | 24 h ouvrées |
| Essentiel | 16,9 h | 95 h | 48 h ouvrées |
| Hors contrat | 16,9 h | 115 h | — |

- Le dispatch ne distingue quasiment pas un client Premium (1 450 € + 190 €/équipement/an) d'un client sans contrat.
- **Intérêt métier :** risque juridique et de churn (« trois clients Confort ont menacé de ne pas renouveler », CODIR septembre).

### D7 — Garanties constructeur : 70 % ratées

- **Fichiers :** `pieces_utilisees.csv`, `parc_equipements.csv` (`marque`, `date_mise_en_service`), `catalogue_pieces.csv`, `garanties_constructeur.csv`, `documents/garanties_fabricants.md`.
- **Règles :** 24 mois Polarys/Glacéo/Vulcane, 12 mois les autres ; consommables exclus ; réclamation sous 60 jours ; avoir = prix d'achat + 65 € forfait MO.
- **Observation :** **223 remplacements éligibles**, **66 réclamés** (30 %) ; ~**50 k€ réclamables** sur 24 mois, **9,5 k€ d'avoirs effectivement reçus** ; 13 réclamations refusées « hors délai ». Polarys (portail 5 min) est le plus réclamé, Inoxa (identifiants détenus par une salariée partie en 2024) le moins (3/35).
- **Maintenant :** 17 réclamations encore dans le délai de 60 jours (~4,3 k€).
- **Limites :** 996 lignes de pièces Lyon sans équipement identifiable (texte libre) → sous-estimation probable.
- **Interview :** acheteuse « j'ai l'impression qu'on en rate la moitié » → c'est pire : 70 %.

### D8 — F-gaz : obligation réglementaire = opportunité commerciale

- **Fichiers :** `parc_equipements.csv` (`fluide`, `charge_kg`, `dernier_controle_etancheite`, `contrat_id`), `documents/memo_fluides_frigorigenes_2026.md`, `grille_tarifaire_2026.md`.
- **Méthode :** t éq. CO₂ = charge × PRG / 1000 ; ≥ 5 t → contrôle annuel ; ≥ 50 t → semestriel.
- **Observation :** **3 309 équipements hors contrat** soumis et **en retard** de contrôle, chez **2 115 clients** → ~**529 k€/an** au tarif catalogue (145 € IDF / 135 € Lyon). Côté clients sous contrat (où Brévane s'est engagée), 518 équipements soumis sont aussi en retard → risque DREAL.
- **Données manquantes :** 27 % du parc Lyon sans charge renseignée (1 854 équipements frigorifiques) — la QHSE disait « un tiers ».
- **Interview QHSE :** « Les clients hors contrat avec une grosse chambre froide R404A doivent un contrôle annuel. On ne leur propose jamais. »
- **Limites :** taux de conversion inconnu ; montant = potentiel maximal.

### D9 — Téléphonie

- **Fichier :** `telephonie/appels_aircall.csv` (93 113 appels).
- **Lundi 8-10 h : 32,7 % d'appels perdus** (vs ~13 % le reste du temps) → confirme la responsable SAV.
- **Appels « où en est mon intervention » :** ~24 % des appels SAV proviennent d'un client ayant une visite déjà en attente (mesure objective par fenêtre demande → intervention), et non « la moitié » comme affirmé. Notes agents fréquentes : « tech en retard », « demande quand passe le tech », « où en est la pièce ? », « client relance, pas de date ».
- **Motif non renseigné :** 30 % des appels décrochés (« trop de clics »).
- **Lyon (emails) :** objets « Toujours personne » (209), « ?? technicien » (178), « RE: panne — 3e relance » (167).
- **Limites :** l'heure d'arrivée réelle n'existe pas dans les données (seulement des créneaux de 2 h) → un agent « ETA » risquerait d'inventer.

### D10 — Recouvrement

- **Fichiers :** `factures_idf_sage.csv`, `factures_lyon_ebp.csv`, `crm/clients_idf_sellsy.csv`.
- **Créances échues impayées :** 2 309 factures, **1,9 M€ TTC**.
- **Petites factures :** 1 471 factures < 300 € échues depuis 168 jours en moyenne, **626 jamais relancées** → confirme « les petites factures, je n'y arrive jamais ».
- **Chaînes :** délai de paiement moyen **102 jours** vs 44 jours pour les indépendants.

### D11 — Devis

- **Fichier :** `commerce/devis.csv` (4 864 devis), boîte `devis@`, Teams `#commerce`.
- **Délai médian demande → envoi :** 5 à 7 jours (le commercial dit « 48 h, enfin avant »).
- **Acceptation selon le délai (à type de devis constant) :**

| Type | ≤ 2 j | 3-7 j | > 7 j |
|---|---:|---:|---:|
| Remplacement équipement | 45,5 % | 33,6 % | 30,8 % |
| Réparation lourde | 43,9 % | 37,3 % | 32,1 % |
| Contrat de maintenance | 38,1 % | 32,8 % | 23,4 % |
| Extension / ajout | 40,4 % | 35,0 % | 24,7 % |

- 41 % des devis finissent « sans réponse » → aucun suivi systématique.
- **Limites :** corrélation ; le catalogue ne contient pas de prix d'équipements neufs → impossible de générer des devis de remplacement chiffrés sans inventer des données.

### D12 — Prospects contrats

- **Observation :** **1 908 clients hors contrat** ont eu **≥ 3 pannes en 12 mois** et ont dépensé en moyenne **1 533 €/an** en dépannages ; un contrat Confort pour 2 équipements coûte 1 110 €/an.
- **Interview commercial :** « Je ne sais pas quels clients ont trois pannes par an sans contrat. Ce sont mes meilleurs prospects et je ne les vois pas. »

### D13 — Doublons et fragmentation

- 90 SIRET en doublon (53 au sein de Sellsy, 37 entre Sellsy et EBP). 58 clients lyonnais (CP 69) ont été recréés dans Sellsy par Paris (préfixe `CLI-3xxxx`) → confirme le directeur Lyon.
- Volume réel limité : un « company brain » centré sur la déduplication aurait peu de valeur.

---

## 4. Opportunités produit

### A. Bon Parlé — compte rendu vocal → facture juste + actions
1. **Utilisateur :** technicien Lyon (puis tous) ; bénéficiaires : facturation, ADV, acheteuse, QHSE.
2. **Problème :** bons papier perdus/tardifs, erreurs de règles contrat, garanties et demandes de devis perdues.
3. **Preuves :** D1, D2, D4, D7, D11 ; expérience naturelle Paris papier → app.
4. **Fonctionnement :** dictée FR → extraction structurée → résolution client/équipement → moteur de règles → bon validé + actions.
5. **IA :** speech-to-text FR, extraction d'entités dans du français de terrain, rédaction des réclamations.
6. **Architecture :** front mobile + API + moteur de règles + bundle de données + LLM.
7. **Difficulté :** moyenne.
8. **Risques :** reconnaissance vocale en live, erreurs d'extraction.
9. **Démo :** très forte (voix → euros en 10 s).
10. **Valeur :** ~215 k€ non facturés + ~60 k€ litiges + garanties.
11. **Déployable :** oui.
12. **Point faible :** c'est l'exemple cité par les organisateurs → d'autres équipes le feront.

### B. Lundi Matin — file d'actions « argent » du back-office
1. **Utilisateur :** assistante facturation, responsable contrats, acheteuse, recouvrement.
2. **Problème :** personne ne voit ce qui fuit ni quoi faire lundi.
3. **Preuves :** D1, D2, D3, D7, D10.
4. **Fonctionnement :** chaque nuit, rapprochement interventions ↔ factures ↔ contrats ↔ garanties → cartes d'action triées par € et échéance, brouillon préparé par l'IA, validation humaine en 1 clic.
5. **IA :** rédaction (propositions, avoirs, réclamations, relances) ; le reste est déterministe.
6. **Architecture :** batch + API + UI liste.
7. **Difficulté :** faible à moyenne.
8. **Risques :** ressembler à un dashboard.
9. **Démo :** bonne (gros chiffres, actions concrètes).
10. **Valeur :** très élevée et certaine.
11. **Déployable :** oui.

### C. Pièce Trouvée — dispatch conscient des pièces + kit pré-visite
1. **Utilisateur :** planificateurs IDF et Lyon.
2. **Problème :** revisites, pièces introuvables, SLA ignorés.
3. **Preuves :** D4, D5, D6.
4. **Fonctionnement :** pour chaque job du planning, où est la pièce (magasin, camion, autre site) ; suggestion de pièces à emporter selon équipement + symptôme + historique ; priorisation par formule contrat.
5. **IA :** prédiction probabiliste de la pièce ; explication en français.
6. **Difficulté :** moyenne (sans routage géographique).
7. **Risques :** valeur en heures, moins en euros ; signal synthétique modéré.
8. **Démo :** forte sur les données live (« 30 jobs sur 43 peuvent partir aujourd'hui »).
9. **Valeur :** ~9 700 h/an, FTFR.

### D. Moteur de croissance contrats
1. **Utilisateur :** commerciaux, responsable contrats.
2. **Problème :** renouvellements non envoyés, F-gaz non proposé, prospects invisibles.
3. **Preuves :** D3, D8, D12.
4. **Fonctionnement :** 4 listes (renouvellements dus, reconquête, F-gaz obligatoire, pannes fréquentes) + proposition personnalisée chiffrée avec l'historique réel du client.
5. **IA :** argumentaire personnalisé.
6. **Difficulté :** faible.
7. **Risques :** revenu dépendant de la conversion.
8. **Démo :** correcte.
9. **Valeur :** récurrent, élevé.

### E. Agent statut client (« quand passe le technicien ? »)
1. **Utilisateur :** clients, SAV.
2. **Preuves :** D9.
3. **IA :** agent conversationnel / vocal.
4. **Risques majeurs :** pas d'heure d'arrivée réelle dans les données → l'agent inventerait (UI mensongère) ; téléphonie lourde à intégrer.
5. **Verdict :** non recommandé.

### F. Copilote diagnostic pour techniciens juniors
1. **Utilisateur :** technicien junior.
2. **Preuves :** D4, entretien 09 (« tout est dans la tête des anciens »).
3. **IA :** recherche de cas similaires dans 54 k interventions.
4. **Risques :** comptes rendus synthétiques parfois incohérents avec le symptôme → recommandations peu fiables.
5. **Verdict :** intéressant mais risqué en démo.

### G. Company Brain / vue 360 Paris-Lyon (chat)
1. **Preuves :** D13 (faible volume réel).
2. **Verdict :** rejeté — c'est le « chat avec vos CSV » que les organisateurs disent ne pas gagner.

---

## 5. Classement final

Notes sur 10, pondération : valeur 30 %, démo 25 %, faisabilité 20 %, originalité 15 %, fiabilité 10 %.

| Concept | Valeur | Démo | Faisabilité | Originalité | Fiabilité | **Score** |
|---|---:|---:|---:|---:|---:|---:|
| B. Lundi Matin | 9 | 7 | 8 | 6 | 8 | **7,75** |
| **A+B. Bon Parlé (combiné)** | 9 | 9 | 6 | 7 | 6 | **7,65** |
| D. Croissance contrats | 8 | 7 | 8 | 7 | 8 | 7,60 |
| A. Voix seule | 8 | 9 | 7 | 5 | 6 | 7,40 |
| C. Pièce Trouvée | 7 | 8 | 7 | 8 | 7 | 7,40 |
| F. Copilote junior | 6 | 7 | 7 | 6 | 6 | 6,45 |
| E. Agent statut | 6 | 7 | 5 | 5 | 4 | 5,70 |
| G. Company brain | 5 | 5 | 6 | 3 | 5 | 4,90 |

**Lecture honnête :** B est légèrement devant au score brut grâce à sa fiabilité, mais il est faible sur l'effet « aha » et sur l'Étoile Polaire (le technicien). Le combiné A+B obtient la meilleure démo et la meilleure valeur, au prix d'un risque technique plus élevé — risque **neutralisé** en construisant B en premier (B devient le plan de secours, sans travail perdu).

---

## 6. Recommandation

### Bon Parlé — *« Le technicien parle, Brévane facture juste. »*

**Le problème précis :** à Lyon, 18 techniciens remplissent des bons papier recopiés des jours plus tard ; ~11 % des interventions facturables ne sont jamais facturées, des clients sous contrat reçoivent des factures injustifiées, les garanties et demandes de devis se perdent. L'app de Paris a été refusée (8,4 k€/an de licences, EBP non connecté).

**Ce que fait le produit :**
1. Le technicien choisit son nom (fini l'ambiguïté des initiales), puis dicte ou tape en français : *« Comptoir de Jeanne, lave-vaisselle à capot, j'ai changé la pompe de vidange Inoxa, une heure et quart, le client veut un devis pour la vitrine. »*
2. L'IA extrait les champs et propose le client et l'équipement correspondants (confirmation en 1 tap).
3. Le moteur de règles calcule : contrat actif ? formule ? → lignes facturables + **raison en clair** (« Client Confort : déplacement et main-d'œuvre inclus, seule la pièce est facturée »).
4. Il détecte : garantie constructeur éligible (+ date limite + réclamation pré-remplie), demande de devis (transmise à l'ADV), obligation F-gaz (entrée registre).
5. Tout atterrit dans la **vue Bureau** : file d'actions par service, plus ce qui est **encore récupérable aujourd'hui** : 191 interventions Lyon encore facturables dans la fenêtre des 6 semaines (~37 k€), 62 contrats à renouveler sans proposition (~80 k€/an), 17 garanties dans le délai (~4,3 k€).

**Pourquoi elle est meilleure que les autres :**
- La valeur est **prouvée par les propres données de Brévane** (Paris papier → app : 10,6 % → 3,5 % de non-facturé, J+16 → J+2).
- Elle répond aux **trois questions de la présidente** dans un seul produit.
- Elle colle à l'**Étoile Polaire** du hackathon : un technicien français, un téléphone, zéro formulaire.
- Coût < 10 k€, zéro embauche, zéro licence.

**Pourquoi ce n'est pas un chatbot :** le cœur est un **moteur de règles déterministe et testé** (on peut montrer qu'il reproduit les vraies factures parisiennes). Le LLM ne sert que là où il est irremplaçable : comprendre du français de terrain et rédiger des documents.

**Différenciation vs les autres équipes « vocales » :** elles s'arrêteront à la transcription ; nous allons jusqu'à l'**euro juste**, avec la preuve sur 24 mois d'historique.

**Comment cela devient un vrai produit :** même moteur branché ensuite sur l'app Paris (les 3,5 % résiduels, les garanties), canal WhatsApp réel, export EBP/Sage, puis extension aux renouvellements automatiques et au F-gaz → c'est la couche « Autonomous Operations » de Kaoly, réplicable chez d'autres PME de maintenance.

**Ce qui est construisible aujourd'hui :** moteur + bundle + vue Bureau (déterministe), puis capture voix/texte + extraction. Le reste est secondaire.

### Solution de secours
Si la voix ou l'extraction LLM se révèlent non fiables : **Lundi Matin** (concept B) avec saisie texte ou sélection d'une intervention historique comme « nouvelle entrée ». Il utilise le même moteur et les mêmes données — rien n'est perdu, et il est construit en premier.

---

## 7. MVP proposé

### Fonctionnalités indispensables
1. **Moteur de règles** (contrats 2026, grille tarifaire, garanties, F-gaz) — entrée : intervention structurée ; sortie : lignes facturables, raisons, drapeaux garantie/devis/F-gaz.
2. **Écran Technicien (mobile, français)** : choix du technicien → dictée (micro navigateur) ou texte → extraction → confirmation client/équipement parmi des candidats.
3. **Écran Bon validé** : ce qui est facturé (€), ce qui ne l'est pas et pourquoi, réclamation garantie pré-remplie avec échéance, demande de devis.
4. **Écran Bureau** : file des actions générées + 3 listes récupérables (facturation Lyon dans la fenêtre des 6 semaines, renouvellements sans proposition, garanties dans les 60 jours), chaque carte avec une action réelle (marquer traité, générer le brouillon).
5. **Accueil sans login** avec sélecteur de rôle (Technicien / Bureau).

### Fonctionnalités secondaires (si avance)
- Brouillon de proposition de renouvellement rédigé par l'IA avec l'historique client.
- Export CSV importable dans EBP.
- Suggestion « pièces à emporter » (concept C).
- Affichage du niveau de contrat et du SLA sur les jobs du planning.

### Fonctionnalités abandonnées
Routage / cartes, téléphonie, intégration WhatsApp réelle, fusion CRM Paris/Lyon, maintenance prédictive, graphiques décoratifs, chatbot généraliste, génération de devis chiffrés (pas de prix équipements dans les données).

### Parcours utilisateur
Technicien : sélection nom → dictée → confirmation → bon validé (30 s).
Bureau : ouverture → actions triées par € / échéance → brouillon → « traité ».

### Entrées / sorties
- **Entrées :** voix ou texte FR, identité technicien, bundle (clients Paris + Lyon, parc, contrats, catalogue, stock, historique).
- **Sorties :** bon structuré JSON, lignes de facturation, réclamation garantie, demande de devis, entrée registre F-gaz, file d'actions.

### Composants
- **Backend :** API (extraction, résolution, moteur, actions), bundle de données précalculé, stockage simple des bons créés pendant la démo (SQLite ou mémoire + fichier).
- **Frontend :** 3 écrans mobile-first, français, grandes zones tactiles (≥ 44 px).
- **Agents IA :** (1) extracteur (LLM avec sortie JSON contrainte), (2) rédacteur (réclamations, propositions). Pas d'orchestration multi-agents inutile.
- **Outils :** Python (pandas/DuckDB déjà opérationnels), FastAPI, SQLite, Web Speech API fr-FR, API LLM (Claude).
- **API externes :** LLM ; éventuellement speech-to-text serveur si crédits sponsor.

### Tests indispensables
1. **Moteur vs factures réelles Paris** : taux de concordance publié dans le README (preuve anti-« fake data »).
2. **Jeu d'évaluation extraction** : 25 vraies observations Lyon → client, équipement, pièces attendus.
3. **Cas limites** : client absent, retour, Premium, Lyon sans référence équipement, initiales en double.
4. **Smoke test** navigation privée, mobile et desktop, aucune chaîne `localhost`, `check_submission.py`.

---

## 8. Architecture prévisionnelle

```mermaid
flowchart LR
  subgraph Build["Build-time (hors ligne)"]
    D["20 exports CSV/JSONL<br/>Paris Sellsy/Sage + Lyon EBP/papier"] --> N["Normalisation Python<br/>DuckDB (; BOM, décimales FR, dates mixtes)"]
    N --> V["Validation du moteur<br/>vs vraies factures IDF"]
    N --> S["Bundle compact<br/>clients · parc · contrats · catalogue · stock · récupérables"]
  end
  subgraph Run["Runtime (un seul service cloud)"]
    T["Technicien FR<br/>mobile, voix ou texte"] --> STT["Web Speech fr-FR<br/>(repli texte)"]
    STT --> X["LLM extraction<br/>JSON contraint"]
    S --> R["Résolution<br/>client / équipement / technicien"]
    X --> R --> E["Moteur déterministe<br/>contrat · grille · garantie · F-gaz"]
    E --> C["Bon validé<br/>lignes € + raisons"]
    E --> Q["File Bureau<br/>facturation · ADV · achats · QHSE"]
    Q --> L["LLM rédaction<br/>réclamations · propositions"]
    L --> H["Validation humaine<br/>1 clic"]
  end
  S --> Run
```

### Choix techniques recommandés
- **Un seul service FastAPI** qui sert l'API et le front (HTML + petite couche JS, ou build Vite), déployé sur Railway ou Render. Justification : un seul langage (Python, où toute l'analyse existe déjà), moteur réutilisé par les tests, pas de services multiples.
- **Alternative :** Next.js sur Vercel si Charles est nettement plus rapide en TypeScript (le moteur serait alors réécrit en TS).
- **Données :** bundle SQLite/JSON < 25 Mo généré au build ; pas de parsing des 48 Mo à chaque requête.
- **Confidentialité :** données 100 % synthétiques et API externes explicitement autorisées ; on n'envoie au LLM que le minimum (texte du bon + quelques candidats). Clés API uniquement en variables d'environnement.

---

## 9. Organisation de l'équipe

| # | Tâche | Responsable | Objectif / résultat attendu | Fichiers | Dépendances | Validation | Agent ? |
|---|---|---|---|---|---|---|---|
| T1 | Squelette + déploiement live | Charles | URL publique HTTPS « Hello Brévane » | `app/`, config hébergeur | Choix stack | URL en navigation privée | Non |
| T2 | Spécification des règles | Leopold | Tableau règles + 15 cas de test issus des données | `docs/regles.md`, `tests/cases.json` | — | Relu par Charles | Partiel |
| T3 | Moteur de règles + tests | Charles | Module Python + tests verts + % concordance IDF | `engine/` | T2 | Tests + taux publié | Oui (worktree `engine`) |
| T4 | Bundle de données + listes récupérables | Leopold | SQLite/JSON < 25 Mo + 3 listes | `data_build/` | — | Chiffres = rapport | Oui (worktree `data_build`) |
| T5 | Prompt d'extraction + jeu d'éval | Leopold | Prompt + 25 cas réels + score | `extraction/`, `eval/` | T4 | Précision mesurée | Partiel |
| T6 | Front 3 écrans FR mobile | Agent supervisé par Charles | Écrans cliquables, zéro bouton mort | `web/` | T1 | 4 viewports OK | Oui (worktree `web`) |
| T7 | Intégration API + bout en bout | Charles | Boucle complète voix/texte → bon → Bureau | `app/` | T3, T4, T5, T6 | Démo complète en live | Non |
| T8 | README, diagramme, démo, pitch, business model | Leopold | 5 éléments de soumission prêts | `README.md`, `docs/` | T7 | `check_submission.py` OK | Partiel |

**Parallélisation (Git Worktrees, à créer après validation) :** `engine/`, `data_build/` et `web/` ne touchent pas les mêmes fichiers. Charles garde seul `app/` (intégration) et la branche principale.

**Linear (projet Kaoly-Hackathon) :** une issue par tâche T1–T8, à créer après validation du concept.

---

## 10. Plan d'exécution

Hypothèse : il est environ 11 h 00 ; fin du build à 17 h 30.

| Heure | Étape | Jalon |
|---|---|---|
| 11:00–11:30 | Validation concept, clés API, stack, team name, issues Linear | Décisions prises |
| 11:30–12:30 | T1 squelette déployé · T2 spec règles · T4 bundle (en parallèle) | **J1 : URL live** |
| 12:30–14:30 | T3 moteur + tests · vue Bureau sur historique · T6 écrans | **J2 : solution de secours déployée** |
| 13:00 | Déjeuner (sans couper le déploiement continu) | — |
| 14:30–16:00 | T5 extraction · capture voix/texte · écran Bon validé · T7 intégration | **J3 : boucle complète live** |
| 16:00–16:45 | Bugs, mobile, textes FR, suppression des boutons morts, états de chargement / erreur | Qualité |
| 16:45–17:15 | Gel du code, enregistrement démo, README, diagramme IA, `check_submission.py` | **J4 : soumission prête** |
| 17:15–17:30 | Soumission BuilderBase (5 éléments) | **Soumis** |

Règle : à 14:30, si J2 n'est pas en ligne, on abandonne la voix et on polit la solution de secours.

---

## 11. Risques

| Risque | Probabilité | Impact | Parade |
|---|---|---|---|
| Reconnaissance vocale navigateur instable sur scène / Wi-Fi | Moyenne | Élevé | Saisie texte toujours disponible ; démo enregistrée de secours ; phrase testée à l'avance |
| Extraction LLM erronée | Moyenne | Moyen | Confirmation 1 tap parmi des candidats ; moteur déterministe ; jeu d'éval |
| Latence / cold start | Moyenne | Moyen | Hébergeur sans mise en veille ou pré-chauffage avant démo |
| Effet « dashboard » | Moyenne | Moyen | Chaque carte = une action réelle ; pas de graphiques décoratifs |
| Approximations de couverture contrat à Lyon | Élevée | Faible | Raison affichée + statut « à vérifier » ; limites documentées |
| Périmètre trop large | Élevée | Élevé | Solution de secours d'abord ; liste explicite de ce qui est abandonné |
| Similarité avec d'autres équipes « voix » | Élevée | Moyen | Pitch centré sur « l'euro juste » et la preuve historique |
| Fuite de clé API | Faible | Élevé | Variables d'environnement, `.gitignore`, revue avant push |
| Accusation de données en dur | Faible | Très élevé | Tous les chiffres calculés au build depuis `data/` ; script reproductible ; entrée libre testable par le jury |

---

## 12. Démonstration

### Scénario < 60 secondes
- **0–10 s — Le problème.** « À Lyon, 18 techniciens travaillent encore sur papier. Une intervention facturable sur neuf n'est jamais facturée, et des clients sous contrat reçoivent des factures qu'ils ne devraient pas payer. »
- **10–40 s — Le produit.** Un téléphone. Le technicien parle en français. La carte apparaît : client reconnu, contrat Confort → « déplacement inclus, non facturé », pièce facturée, garantie Inoxa réclamable avant le JJ/MM avec réclamation prête, demande de devis envoyée à l'ADV.
- **40–55 s — L'impact.** Vue Bureau : « Ce matin : 62 contrats expirent sans proposition (80 k€/an), 191 interventions Lyon encore facturables (37 k€), 17 garanties à réclamer. »
- **55–60 s — La preuve.** « Paris l'a prouvé : avec l'app, le non-facturé est passé de 10,6 % à 3,5 %. Bon Parlé apporte ça à Lyon pour moins de 10 k€, sans embauche. »

### Version finale sur scène (3 min)
Ajouter : la démonstration d'une **entrée inédite proposée par le jury**, la vérification du moteur contre les factures réelles, le diagramme d'orchestration IA, et le modèle économique.

---

## 13. Questions à trancher

1. **Concept :** validez-vous Bon Parlé (A+B), ou préférez-vous partir directement sur la solution de secours B (Lundi Matin) ?
2. **Stack :** Charles est-il plus rapide en Python (FastAPI) ou en TypeScript (Next.js / Vercel) ?
3. **API :** quelle clé LLM avons-nous (crédits sponsor ou personnelle) ? Acceptons-nous la reconnaissance vocale du navigateur, ou faut-il une API speech-to-text ?
4. **Périmètre Bureau :** quels 3 types d'actions garde-t-on ? Proposition : facture à émettre ou corriger, renouvellement, garantie.
5. **Équipe et démo :** nom d'équipe ; démo en voix live ou enregistrement + live ?
6. **Linear :** créer les issues T1–T8 dans Kaoly-Hackathon une fois le concept validé ?

---

## Annexe A — Méthodologie et limites

- **Chargement :** loader officiel exécuté (20 fichiers OK), puis normalisation complète dans DuckDB : séparateurs `;` + BOM pour Lyon, décimales françaises, dates mixtes `jj/mm/aa`, durées `1h16`.
- **Facturation attendue :** reconstituée par intervention à partir de `conditions_contrats_2026.md` et `grille_tarifaire_2026.md`. Contrat actif déterminé par `contrat_id` (Paris) ou par client + dates de contrat (Lyon). Factures Lyon sans `Réf. bon` rapprochées par client et date (fenêtre 0–60 jours).
- **Annualisation :** montants sur 24 mois divisés par 2, sauf mention contraire. Pour Paris en mode app, la période est de 18 mois.
- **Revisites :** IDF `type = revisite`, Lyon `Type = RETOUR`. Le coût est calculé avec le trajet + la durée sur site moyens à Paris.
- **Garanties :** éligibilité = date d'intervention ≤ mise en service + durée de garantie de la marque, hors familles consommables (FLUID, FILTR, JOINT, SONDE, THERM, CONTA, CONDO).
- **F-gaz :** PRG du mémo QHSE ; seuils de 5 t et 50 t éq. CO₂ ; « en retard » = dernier contrôle avant le 01/12/2025 (annuel) ou le 01/06/2026 (semestriel).
- **Appels « statut » :** appel SAV d'un client ayant une demande ouverte (entre `date_demande` + 30 min et la visite).
- **Limites générales :**
  - données synthétiques ;
  - corrélations non causales (devis, renouvellements) ;
  - Lyon : équipement souvent en texte libre ;
  - date exacte du snapshot de stock inconnue ;
  - montants F-gaz = potentiel maximal.

## Annexe B — Interviews vs données : tableau de vérité

| Affirmation | Qui | Verdict | Donnée |
|---|---|---|---|
| « On facture tout ce qu'on fait » | Présidente | ❌ Faux | 3,5 % (app) à ~11 % (papier) de facturables non facturés |
| « 9 pannes sur 10 au premier passage » | Planificateur IDF | ❌ Faux | 68,9 % |
| « 80 % de résolution au premier passage » | Directeur des opérations | ❌ Surestimé | 68-69 % |
| « 1 panne sur 5 nécessite un retour » | CODIR septembre | ❌ Sous-estimé | ~1 sur 3 |
| « Moitié moins de revisites qu'à Paris » | Directeur Lyon | ❌ Faux | Ratio identique, 0,34 |
| « Lundi 8-10 h, on perd 1 appel sur 3 » | Responsable SAV | ✅ Vrai | 32,7 % |
| « La moitié des appels, c'est pour savoir quand vient le tech » | Responsable SAV | ⚠️ Exagéré | ~24 % objectivement mesurés |
| « On rate la moitié des garanties » | Acheteuse | ⚠️ Pire | 70 % ratées |
| « Un tiers des charges manquantes à Lyon » | QHSE | ✅ Proche | 27 % |
| « On facture parfois le déplacement aux clients Confort » | Planificatrice Lyon | ✅ Vrai | 268 dépannages Confort facturés à tort |
| « Les chaînes paient à 90-120 jours » | Recouvrement / DAF | ✅ Vrai | 102 jours en moyenne |
| « Devis en 48 h… avant » | Commercial | ✅ Vrai | Médiane 5-7 jours |
| « Le kit, c'est thermostats et joints ; les pannes, c'est cartes et ventilateurs EC » | Technicien senior | ✅ Vrai | Les familles de pièces les plus manquantes sont hors kit |
| « Paris crée des doublons de nos clients » | Directeur Lyon | ✅ Vrai mais limité | 58 clients Lyon recréés dans Sellsy |

## Annexe C — Modèle économique pour Marion

- **Coût actuel évité :** les licences de l'app Lyon (18 × 39 €/mois = 8,4 k€/an) refusées ; aucune intégration EBP nécessaire.
- **Offre :** 29 €/technicien/mois, en commençant par Lyon (18 techniciens ≈ 6,3 k€/an, sous le seuil de 10 k€ d'autorisation). Alternative : rémunération au succès (% du CA récupéré).
- **Coût d'exploitation IA :** ~6 500 bons/an à Lyon × quelques centimes par extraction → moins de quelques centaines d'euros par an.
- **Retour attendu (ordres de grandeur annuels) :**
  - non-facturé Lyon ~100 k€ ;
  - litiges ~60 k€ ;
  - garanties ~20 k€ ;
  - renouvellements sauvés ~85 k€ (72 % des 117 k€ perdus par an) ;
  - total ≈ **250 à 400 k€/an**, soit 25 à 40 % de l'objectif d'1 M€ du plan de sauvegarde, sans embauche.
- **Cash à court terme :** 37 k€ de facturation Lyon encore dans la fenêtre des 6 semaines + 80 k€ de contrats à renouveler d'ici février.

## Annexe D — Contraintes de soumission

À livrer sur BuilderBase avant **17 h 30** :
1. Nom de l'équipe.
2. Dépôt GitHub public avec des commits du jour.
3. URL frontend accessible sans authentification (pas de localhost, pas de ngrok).
4. Lien de démonstration (vidéo ≤ 2 min recommandée).
5. Diagramme d'orchestration IA (build-time + runtime) dans le README et sur BuilderBase.

Règles clés :
- disqualification si la démo ne tourne qu'en local ;
- disqualification si des résultats en dur sont présentés comme du live ;
- disqualification si l'équipe ne sait pas expliquer son architecture ;
- aucun bouton mort, aucune valeur `snake_case` brute dans l'interface, interface en français pour les utilisateurs terrain ;
- auto-vérification : `python3 scripts/check_submission.py --url <URL>` à 17 h 00.
