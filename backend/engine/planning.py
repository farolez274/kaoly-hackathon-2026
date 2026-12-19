"""Planning enrichi : contrat, urgence réelle, pièce probable, où elle est, déblocage validé par un humain."""
import datetime as dt
import pathlib
import sqlite3

from . import parts, priority
from .i18n import t, est_en

ROOT = pathlib.Path(__file__).resolve().parents[2]
BUNDLE = ROOT / "data_build" / "bundle.sqlite"
ETAT = ROOT / "data_build" / "etat.sqlite"
TYPES = {"depannage": ("Dépannage", "Repair"), "revisite": ("Revisite (retour pièce)", "Return visit (part)"), "preventive": ("Visite préventive", "Preventive visit")}
STATUTS = {"planifiee": ("Planifiée", "Planned"), "en_cours": ("En cours", "In progress"), "en_attente_piece": ("En attente de pièce", "Waiting for a part")}
RESULTATS = {"resolu": ("résolu", "resolved"), "non_resolu": ("non résolu", "unresolved"), "piece_a_commander": ("pièce à commander", "part to order"), "devis_a_faire": ("devis à faire", "quote to do")}


def bundle():
    if not BUNDLE.exists():
        import importlib.util
        spec = importlib.util.spec_from_file_location("build_bundle", ROOT / "data_build" / "build_bundle.py")
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); m.build(BUNDLE)
    return sqlite3.connect(f"file:{BUNDLE}?mode=ro", uri=True, check_same_thread=False)


def etat():
    db = sqlite3.connect(ETAT, check_same_thread=False)
    db.execute("create table if not exists deblocages(planif_id text primary key, niveau int, lieu text, qui text, piece_ref text, valide_le text)")
    db.execute("create table if not exists demandes(id integer primary key autoincrement, cree_le, client_ref, client_nom, numero, equipement_id, equipement, message, niveau, formule, echeance, piece_ref, piece_libelle, piece_ou, technicien, technicien_nom, agence)")
    db.execute("create table if not exists refus(planif_id text primary key, motif text, refuse_le text)")
    return db


class Erreur(Exception):
    def __init__(self, code, message):
        self.code, self.message = code, message


def _piece(db, ref):
    r = db.execute("select libelle, famille from catalogue where ref=?", (ref,)).fetchone()
    return {"ref": ref, "libelle": r[0] if r else ref, "famille": r[1] if r else None}


def _meme(o, niveau, lieu, qui):
    return o["niveau"] == niveau and o["lieu"] == lieu and o["qui"] == qui


def calculer(db=None, st=None):
    db, st = db or bundle(), st or etat()
    cols = [r[1] for r in db.execute("pragma table_info(planifiees)")]
    jobs = [dict(zip(cols, r)) for r in db.execute("select * from planifiees")]
    noms = {m: f"{p} {n}" for m, p, n in db.execute("select matricule, prenom, nom from salaries")}
    stocks = parts.Stocks(db)
    refus = {r[0]: r for r in st.execute("select planif_id, motif, refuse_le from refus")}
    ref_date = min(j["date_prevue"] for j in jobs)  # jour de l'export du planning
    valides = {r[0]: r for r in st.execute("select planif_id, niveau, lieu, qui, piece_ref, valide_le from deblocages")}
    jmap = {j["planif_id"]: j for j in jobs}
    for pid, (_, niveau, lieu, qui, ref, _) in valides.items():  # un déblocage validé garde sa pièce réservée
        j = jmap.get(pid)
        opt = next((o for o in stocks.localiser(ref, j["technicien"], j["agence"]) if _meme(o, niveau, lieu, qui)), None) if j else None
        if opt:
            stocks.reserver(opt)

    for j in jobs:
        eq = db.execute("select type, marque, modele, localisation, contrat_id from parc where equipement_id=?", (j["equipement_id"],)).fetchone()
        j["equipement"] = dict(zip(("type", "marque", "modele", "localisation"), eq[:4])) if eq else None
        j["contrat"] = priority.contrat_actif(db, j["equipement_id"], j["date_prevue"])
        orig = db.execute("select date_demande from interventions where id=?", (j["intervention_origine"],)).fetchone() if j["intervention_origine"] else None
        j["demande_origine"] = orig[0] if orig else None
        j["urgence"] = priority.evaluer(j, j["contrat"], j["demande_origine"], ref_date)
        j["technicien_nom"] = noms.get(j["technicien"])
        j["type_libelle"], j["statut_libelle"] = t(*TYPES[j["type"]]), t(*STATUTS[j["statut"]])
    jobs.sort(key=lambda j: j["urgence"]["cle"])

    for j in jobs:
        j["piece"], j["deblocage"] = None, None
        if j["piece_attendue"]:
            j["piece"] = {**_piece(db, j["piece_attendue"]), "source": t("Connue (bon d'origine)", "Known (original work order)"), "candidates": []}
        elif j["type"] == "depannage" and j["equipement_id"]:
            cand = parts.predire(db, j["equipement_id"])
            for c in cand:
                o = stocks.localiser(c["ref"], j["technicien"], j["agence"]) if c["ref"] else []
                c["ou"] = o[0]["lieu"] + (f" ({o[0]['qui']})" if o[0]["qui"] else "") if o else t("Introuvable en stock", "Not in stock")
            if cand:
                j["piece"] = {"ref": cand[0]["ref"], "libelle": cand[0]["libelle"], "famille": cand[0]["famille"],
                              "source": t("Prévue d'après l'historique", "Predicted from history"), "candidates": cand}
        if j["statut"] != "en_attente_piece" or not j["piece"]:
            continue
        v = valides.get(j["planif_id"])
        if v:
            j["deblocage"] = {"etat": "valide", "valide_le": v[5], "proposition": {"niveau": v[1], "lieu": v[2], "qui": v[3]}, "options": []}
            continue
        opts = stocks.localiser(j["piece"]["ref"], j["technicien"], j["agence"])
        if j["planif_id"] in refus:  # refusé par un humain : pas de réservation de stock
            _, motif, quand = refus[j["planif_id"]]
            j["deblocage"] = {"etat": "refuse", "motif": motif, "refuse_le": quand, "proposition": opts[0] if opts else None, "options": opts}
            continue
        if opts:
            stocks.reserver(opts[0])  # réservation provisoire pour que 2 jobs ne comptent pas la même dernière pièce
        j["deblocage"] = {"etat": "propose" if opts else "impossible", "proposition": opts[0] if opts else None, "options": opts}

    att = [j for j in jobs if j["statut"] == "en_attente_piece"]
    bandeau = {"jobs": len(jobs), "en_attente_piece": len(att),
               "debloques": sum(j["deblocage"]["etat"] == "valide" for j in att if j["deblocage"]),
               "peuvent_partir": sum(j["deblocage"]["etat"] == "propose" for j in att if j["deblocage"]),
               "a_commander": sum(j["deblocage"]["etat"] == "impossible" for j in att if j["deblocage"]),
               "refuses": sum(j["deblocage"]["etat"] == "refuse" for j in att if j["deblocage"]),
               "critiques": sum(j["urgence"]["niveau"] == "Critique" for j in jobs),
               "depannages_sous_engagement": sum(j["type"] == "depannage" and bool(j["urgence"]["formule"]) for j in jobs)}
    return jobs, bandeau


def demandes(st=None):
    st = st or etat()
    cols = [r[1] for r in st.execute("pragma table_info(demandes)")]
    return [dict(zip(cols, r)) for r in st.execute("select * from demandes order by id desc")]


def public(j):
    j = {k: v for k, v in j.items() if k != "equipement_id"} | {"equipement_id": j["equipement_id"]}
    j["urgence"] = {k: v for k, v in j["urgence"].items() if k != "cle"}
    for o in (j.get("deblocage") or {}).get("options", []) + [(j.get("deblocage") or {}).get("proposition") or {}]:
        o.pop("cle", None)
    return j


def debloquer(planif_id, niveau=None):
    db, st = bundle(), etat()
    jobs, _ = calculer(db, st)
    j = next((x for x in jobs if x["planif_id"] == planif_id), None)
    if not j:
        raise Erreur(404, t("Job introuvable.", "Job not found."))
    d = j["deblocage"]
    if j["statut"] != "en_attente_piece" or not d:
        raise Erreur(409, t("Ce job n'est pas en attente de pièce.", "This job is not waiting for a part."))
    if d["etat"] == "valide":
        raise Erreur(409, t("Ce job est déjà débloqué.", "This job is already released."))
    if d["etat"] == "refuse":
        raise Erreur(409, t("La proposition a été refusée : il faut d'abord la reproposer.", "The proposal was refused: propose it again first."))
    if d["etat"] == "impossible":
        raise Erreur(422, t("Aucune pièce disponible : il faut la commander.", "No part available: it must be ordered."))
    opt = next((o for o in d["options"] if niveau is None or o["niveau"] == niveau), None)
    if not opt:
        raise Erreur(422, t("Cette source de pièce n'est pas disponible.", "This part source is not available."))
    st.execute("insert into deblocages values(?,?,?,?,?,?)", (planif_id, opt["niveau"], opt["lieu"], opt["qui"], j["piece"]["ref"], dt.datetime.now().isoformat(timespec="seconds")))
    st.commit()
    jobs, bandeau = calculer(db, st)
    return public(next(x for x in jobs if x["planif_id"] == planif_id)), bandeau


def _job_attente(planif_id):
    db, st = bundle(), etat()
    jobs, _ = calculer(db, st)
    j = next((x for x in jobs if x["planif_id"] == planif_id), None)
    if not j:
        raise Erreur(404, t("Job introuvable.", "Job not found."))
    if j["statut"] != "en_attente_piece" or not j["deblocage"]:
        raise Erreur(409, t("Ce job n'est pas en attente de pièce.", "This job is not waiting for a part."))
    return db, st, j


def refuser(planif_id, motif):
    db, st, j = _job_attente(planif_id)
    if j["deblocage"]["etat"] != "propose":
        raise Erreur(409, t("Il n'y a pas de proposition à refuser sur ce job.", "There is no proposal to refuse on this job."))
    st.execute("insert into refus values(?,?,?)", (planif_id, motif.strip(), dt.datetime.now().isoformat(timespec="seconds")))
    st.commit()
    jobs, bandeau = calculer(db, st)
    return public(next(x for x in jobs if x["planif_id"] == planif_id)), bandeau


def reproposer(planif_id):
    db, st, j = _job_attente(planif_id)
    if j["deblocage"]["etat"] != "refuse":
        raise Erreur(409, t("Ce job n'a pas de refus à annuler.", "This job has no refusal to cancel."))
    st.execute("delete from refus where planif_id=?", (planif_id,))
    st.commit()
    jobs, bandeau = calculer(db, st)
    return public(next(x for x in jobs if x["planif_id"] == planif_id)), bandeau


def reinitialiser():
    st = etat()
    st.execute("delete from deblocages"); st.execute("delete from refus"); st.execute("delete from demandes"); st.commit()
    return calculer(bundle(), st)[1]


JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def date_fr(iso):
    """Date lisible dans la langue de la requête (le nom est historique)."""
    d = dt.date.fromisoformat(iso[:10])
    if est_en():
        return f"{DAYS[d.weekday()]}, {MONTHS[d.month - 1]} {d.day}"
    return f"{JOURS[d.weekday()]} {d.day}{'er' if d.day == 1 else ''} {MOIS[d.month - 1]}"


def brief(planif_id):
    db = bundle()
    jobs, _ = calculer(db)
    j = next((x for x in jobs if x["planif_id"] == planif_id), None)
    if not j:
        raise Erreur(404, t("Job introuvable.", "Job not found."))
    eq, c, u, p = j["equipement"] or {}, j["contrat"], j["urgence"], j["piece"]
    prenom = (j["technicien_nom"] or "").split(" ")[0]
    cr = j["creneau_prevu"]
    tx = [t(f"Bonjour {prenom}. {j['type_libelle']} chez {j['client_nom']}, le {date_fr(j['date_prevue'])}, créneau {cr.replace('-', ' à ')}.",
            f"Hello {prenom}. {j['type_libelle']} at {j['client_nom']}, {date_fr(j['date_prevue'])}, slot {cr.replace('-', ' to ')}.")]
    tx.append(t(f"Machine : {eq.get('type')} {eq.get('marque')} {eq.get('modele')}, {eq.get('localisation') or 'emplacement non précisé'}.",
                f"Machine: {eq.get('type')} {eq.get('marque')} {eq.get('modele')}, {eq.get('localisation') or 'location not specified'}."))
    tx.append(f"{u['raisons'][0]}." if c else t("Le client n'a pas de contrat.", "The customer has no contract."))
    h = db.execute("select date_demande, symptome, resultat from interventions where equipement_id=? order by date_demande desc limit 3", (j["equipement_id"],)).fetchall()
    n = db.execute("select count(*) from interventions where equipement_id=?", (j["equipement_id"],)).fetchone()[0]
    if n:
        res = t(*RESULTATS[h[0][2]]) if h[0][2] in RESULTATS else t("résultat non noté", "result not recorded")
        tx.append(t(f"Historique de la machine : {n} intervention{'s' if n > 1 else ''}. Dernière le {date_fr(h[0][0])} : {h[0][1] or 'sans symptôme noté'}, {res}.",
                    f"Machine history: {n} intervention{'s' if n > 1 else ''}. Last on {date_fr(h[0][0])}: {h[0][1] or 'no symptom recorded'}, {res}."))
    else:
        tx.append(t("Historique de la machine non disponible (les bons de Lyon n'ont pas d'identifiant d'équipement).", "Machine history not available (Lyon work orders have no equipment identifier)."))
    if p and j["deblocage"]:
        d = j["deblocage"]; o = d["proposition"]
        ou = (t(f"Elle est : {o['lieu']}{' chez ' + o['qui'] if o.get('qui') else ''}.", f"It is at: {o['lieu']}{' with ' + o['qui'] if o.get('qui') else ''}.") if o
              else t("Elle n'est en stock nulle part : à commander.", "It is not in stock anywhere: to be ordered."))
        tx.append(t(f"Pièce à prendre : {p['libelle']}, référence {p['ref']}. ", f"Part to take: {p['libelle']}, reference {p['ref']}. ") + ou)
    elif p:
        tx.append(t(f"Pièce : {p['libelle']}, référence {p['ref']} ({p['source'].lower()}).", f"Part: {p['libelle']}, reference {p['ref']} ({p['source'].lower()})."))
    else:
        tx.append(t("Aucune pièce prévue pour cette visite.", "No part planned for this visit."))
    return {"planif_id": planif_id, "texte": " ".join(tx)}
