"""Priorité réelle d'un job : contrat actif à la date prévue + retard par rapport à l'engagement de la formule
(conditions_contrats_2026.md : Premium 4 h ; Confort 24 h ouvrées ; Essentiel 48 h ouvrées).
shortcut: heures ouvrées = heures calendaires moins les week-ends, sans jours fériés ; à affiner si on a le temps."""
import datetime as dt

ENGAGEMENT = {"Premium": ("calendaires", 4), "Confort": ("ouvrées", 24), "Essentiel": ("ouvrées", 48)}
RANG_FORMULE = {"Premium": 0, "Confort": 1, "Essentiel": 2}


def contrat_actif(db, equipement_id, date_prevue):
    r = db.execute("""select c.contrat_id, c.formule, c.statut, c.date_fin from parc p join contrats c using(contrat_id)
        where p.equipement_id=?""", (equipement_id,)).fetchone()
    if not r:
        return None
    cid, formule, statut, fin = r
    actif = statut == "actif" and (not fin or fin >= date_prevue)
    return {"contrat_id": cid, "formule": formule, "statut": statut, "actif": actif}


def heures_attente(debut, fin, mode):
    h = (fin - debut).total_seconds() / 3600
    if mode == "ouvrées":
        j, we = debut.date(), 0
        while j < fin.date():
            we += j.weekday() >= 5
            j += dt.timedelta(days=1)
        h -= 24 * we
    return h


def evaluer(job, contrat, date_demande_origine):
    """job : dict avec date_prevue, creneau_prevu, priorite. Retourne niveau, raisons et clé de tri (plus petit = plus urgent)."""
    formule = contrat["formule"] if contrat and contrat["actif"] else None
    raisons, retard_h, attente_h = [], None, None
    if formule:
        mode, lim = ENGAGEMENT[formule]
        raisons.append(f"Contrat {formule} actif : engagement {lim} h {mode if mode == 'ouvrées' else ''}".strip())
        if date_demande_origine:
            debut_creneau = dt.datetime.fromisoformat(f"{job['date_prevue']}T{job['creneau_prevu'][:5]}")
            attente_h = heures_attente(dt.datetime.fromisoformat(date_demande_origine), debut_creneau, mode)
            retard_h = attente_h - lim
            raisons.append(f"Créneau prévu {round(attente_h)} h {mode} après la demande" + (f" : engagement dépassé de {round(retard_h)} h" if retard_h > 0 else " : dans l'engagement"))
    elif contrat:
        raisons.append(f"Contrat {contrat['formule']} non actif ({contrat['statut']}) : aucun engagement de délai")
    else:
        raisons.append("Client hors contrat : aucun engagement de délai")
    depasse = retard_h is not None and retard_h > 0
    p = int(job["priorite"][1])
    if depasse:
        niveau = "Critique"
    elif formule in ("Premium", "Confort") and p == 1:
        niveau = "Haute"
    elif p <= 2 or formule:
        niveau = "Normale"
    else:
        niveau = "Basse"
    cle = (0 if depasse else 1, RANG_FORMULE.get(formule, 3), p, -(retard_h or -999), job["date_prevue"], job["creneau_prevu"])
    return {"niveau": niveau, "raisons": raisons, "retard_h": None if retard_h is None else round(retard_h, 1),
            "attente_h": None if attente_h is None else round(attente_h, 1), "formule": formule, "cle": cle}
