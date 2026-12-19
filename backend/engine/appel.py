"""Allô Okyla : identification par téléphone, intention (Claude Haiku, repli par règles), décision déterministe.
L'IA ne fait QUE classer l'intention : client, priorité, pièce et technicien viennent du code et des données."""
import datetime as dt
import json
import os
import re
import unicodedata
import urllib.request

from . import parts, planning, priority
from .i18n import t

MODELE = "claude-haiku-5-5"
INTENTIONS = ("statut", "nouvelle_panne", "autre")
LIBELLE_INTENTION = {"statut": ("Suivi de visite", "Visit follow-up"), "nouvelle_panne": ("Nouvelle panne", "New breakdown"), "autre": ("Autre demande", "Other request")}
MOTS = {  # type d'équipement -> mots du client (sans accents)
    "Vitrine réfrigérée": ["vitrine", "display case", "display fridge"], "Machine à glaçons": ["glacon", "ice machine", "ice maker"], "Armoire réfrigérée": ["armoire", "fridge cabinet", "reach-in"], "Saladette / table réfrigérée": ["saladette", "table refrigeree", "prep table"],
    "Lave-vaisselle à capot": ["lave-vaisselle", "lave vaisselle", "lavevaisselle", "dishwasher"], "Four mixte": ["four", "oven"], "Cellule de refroidissement": ["cellule", "blast chiller"],
    "Fourneau / plaque": ["fourneau", "plaque", "stove", "cooktop"], "Hotte d'extraction": ["hotte", "hood", "extractor"], "Groupe de condensation": ["groupe", "condensing unit"],
    "Chambre froide positive": ["chambre froide", "chambre", "cold room", "walk-in"], "Chambre froide négative": ["chambre froide", "chambre", "cold room", "walk-in", "freezer room"]}


def sans_accents(t):
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")


def tel(v):
    d = "".join(c for c in (v or "") if c.isdigit())
    return ("0" + d[2:]) if d.startswith("33") else d


def maintenant():
    try:
        from zoneinfo import ZoneInfo
        return dt.datetime.now(ZoneInfo("Europe/Paris")).replace(tzinfo=None, microsecond=0)
    except Exception:  # shortcut: sans base de fuseaux, heure du serveur
        return dt.datetime.now().replace(microsecond=0)


def echeance(debut, formule):
    """Échéance contractuelle (pas une heure d'arrivée) : Premium 4 h calendaires ; Confort 24 h / Essentiel 48 h ouvrées (week-ends sautés)."""
    mode, h = priority.ENGAGEMENT[formule]
    if mode == "calendaires":
        return debut + dt.timedelta(hours=h)
    cur, reste = debut, float(h)
    while reste > 0:
        if cur.weekday() >= 5:
            cur = (cur + dt.timedelta(days=7 - cur.weekday())).replace(hour=0, minute=0, second=0)
            continue
        fin_jour = (cur + dt.timedelta(days=1)).replace(hour=0, minute=0, second=0)
        pas = min(reste, (fin_jour - cur).total_seconds() / 3600)
        cur, reste = cur + dt.timedelta(hours=pas), reste - pas
    return cur


# --- intention -------------------------------------------------------------------------------------------------------
def intention_regles(message):
    m = sans_accents(message)
    if re.search(r"quand|quelle heure|a quelle|technicien|passe|venir|vient|rendez-vous|rdv|retard|ou en est|arrive|visite|creneau|\bwhen\b|what time|technician|coming|appointment|\bvisit|schedule|\barrive", m):
        return "statut"
    if re.search(r"panne|marche plus|marche pas|refroidit|chaud|givre|fuite|bruit|demarre|descend|s'arrete|arret|froid|disjoncte|alarme|temperature|ne s'allume|allume plus|produit plus|hs\b|casse|broken|not working|stopped working|won't|doesn't|not cooling|leak|noise|breakdown|frost|too warm", m):
        return "nouvelle_panne"
    return "autre"


def intention_haiku(message, cle):
    consigne = ("Tu classes le message d'un client d'un frigoriste. Réponds UNIQUEMENT par un JSON {\"intention\": \"statut\"|\"nouvelle_panne\"|\"autre\"}. "
                "statut = il demande quand passe le technicien ou où en est une visite ; nouvelle_panne = un équipement est en panne ; autre = facture, devis, contrat, réclamation, tout le reste.")
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", method="POST", headers={
        "x-api-key": cle, "anthropic-version": "2023-06-01", "content-type": "application/json"},
        data=json.dumps({"model": MODELE, "max_tokens": 40, "system": consigne, "messages": [{"role": "user", "content": message}]}).encode())
    with urllib.request.urlopen(req, timeout=8) as r:
        texte = json.load(r)["content"][0]["text"]
    valeur = json.loads(re.search(r"\{.*\}", texte, re.S).group(0))["intention"]
    if valeur not in INTENTIONS:
        raise ValueError("intention hors liste")
    return valeur


def intention(message):
    cle = os.environ.get("ANTHROPIC_API_KEY")
    if not cle:
        return intention_regles(message), t("Règles (aucune clé IA configurée)", "Rules (no AI key configured)")
    try:
        return intention_haiku(message, cle), f"Claude Haiku ({MODELE})"
    except Exception:
        return intention_regles(message), t("Règles (repli : l'IA n'a pas répondu)", "Rules (fallback: the AI did not answer)")


# --- décision --------------------------------------------------------------------------------------------------------
def equipement_cite(db, client_ref, message):
    """La machine citée par le client, seulement si un seul équipement du client correspond ; sinon None (un humain tranche)."""
    m = sans_accents(message)
    eqs = db.execute("select equipement_id, type, marque, modele, localisation, agence from parc where client_ref=?", (client_ref,)).fetchall()
    cand = [e for e in eqs if any(w in m for w in MOTS.get(e[1], []))]
    if len(cand) == 1:
        return cand[0]
    return None


def technicien_propose(db, stocks, ref, agence):
    techs = [r[0] for r in db.execute("select matricule from salaries where poste like 'Technicien%' and site=? order by matricule", (agence,))]
    charge = dict(db.execute("select technicien, count(*) from planifiees group by 1").fetchall())
    avec = [t for t in techs if ref and stocks.veh.get((t, ref), 0) > 0]
    pool = avec or techs
    t = min(pool, key=lambda x: (charge.get(x, 0), x)) if pool else None
    return t, bool(avec)


def traiter(numero, message):
    db, st = planning.bundle(), planning.etat()
    n = tel(numero)
    etapes = [{"id": "appel", "titre": t("Appel reçu", "Call received"), "etat": "ok",
               "detail": t(f"Numéro {' '.join(n[i:i + 2] for i in range(0, len(n), 2))}. Message : « {message.strip()} »", f"Number {' '.join(n[i:i + 2] for i in range(0, len(n), 2))}. Message: \"{message.strip()}\"")}]
    cl = db.execute("select client_ref, nom, agence from clients where telephone=?", (n,)).fetchall() if n else []
    client = cl[0] if len(cl) == 1 else None
    tit_client = t("Identification du client", "Customer identification")
    if client:
        etapes.append({"id": "client", "titre": tit_client, "etat": "ok", "detail": t(f"{client[1]} ({client[0]}), reconnu par son numéro de téléphone.", f"{client[1]} ({client[0]}), recognised by phone number.")})
    else:
        etapes.append({"id": "client", "titre": tit_client, "etat": "attention",
                       "detail": t("Plusieurs clients ont ce numéro : à identifier par un humain.", "Several customers share this number: a human must identify them.") if len(cl) > 1
                       else t("Numéro absent du fichier clients : client à identifier par un humain.", "Number not in the customer file: a human must identify the customer.")})
    intent, mode = intention(message)
    etapes.append({"id": "intention", "titre": t("Compréhension de la demande", "Understanding the request"), "etat": "ok", "detail": t(*LIBELLE_INTENTION[intent]) + ".", "mode": mode})
    sortie = {"mode_ia": mode, "intention": intent, "client": client[1] if client else None, "demande": None}

    def fin(titre, etat, detail, reponse):
        etapes.append({"id": "decision", "titre": titre, "etat": etat, "detail": detail})
        etapes.append({"id": "reponse", "titre": t("Réponse à l'appelant", "Reply to the caller"), "etat": "ok", "detail": reponse})
        return sortie | {"etapes": etapes, "reponse": reponse}

    transfert = t("Je vous transfère à un conseiller, il va vous répondre dans un instant.", "I am transferring you to an advisor, who will answer in a moment.")
    tit_humain = t("Transfert à un humain", "Hand-over to a human")
    if not client:
        return fin(tit_humain, "transfert", t("Sans client identifié, Okyla ne crée rien et ne promet rien.", "Without an identified customer, Okyla creates nothing and promises nothing."),
                   t("Je ne reconnais pas votre numéro. ", "I do not recognise your number. ") + transfert + t(" Il vous demandera votre nom et votre code postal.", " They will ask for your name and postcode."))
    nom = client[1]
    if intent == "statut":
        j = db.execute("""select planif_id, date_prevue, creneau_prevu, statut, technicien from planifiees where client_ref=?
            order by date_prevue, creneau_prevu limit 1""", (client[0],)).fetchone()
        if not j:
            return fin(tit_humain, "transfert", t("Aucune visite prévue trouvée pour ce client.", "No planned visit found for this customer."),
                       t("Je ne trouve aucune visite prévue à votre nom. ", "I cannot find any planned visit in your name. ") + transfert)
        quand = t(f"le {planning.date_fr(j[1])}, créneau {j[2].replace('-', ' à ')}", f"on {planning.date_fr(j[1])}, slot {j[2].replace('-', ' to ')}")
        reponse = t(f"Bonjour, {nom}. Votre prochaine visite est prévue {quand}.", f"Hello, {nom}. Your next visit is planned {quand}.")
        if j[3] == "en_attente_piece":
            reponse += t(" Elle dépend de l'arrivée d'une pièce : nous vous rappelons dès qu'elle est là.", " It depends on a part arriving: we will call you back as soon as it is here.")
        return fin(t("Consultation du planning", "Planning lookup"), "ok",
                   t(f"Visite {j[0]} : {quand} (créneau réel du planning, aucune heure d'arrivée inventée).", f"Visit {j[0]}: {quand} (real planning slot, no invented arrival time)."), reponse)
    if intent == "autre":
        return fin(tit_humain, "transfert", t("Ce n'est pas une panne ni un suivi de visite.", "This is neither a breakdown nor a visit follow-up."), t(f"Bonjour, {nom}. ", f"Hello, {nom}. ") + transfert)
    # nouvelle panne
    eq = equipement_cite(db, client[0], message)
    if not eq:
        return fin(tit_humain, "transfert", t("La machine en panne n'est pas identifiable avec certitude parmi le parc du client : un humain confirmera.", "The broken machine cannot be identified with certainty among the customer's equipment: a human will confirm."),
                   t(f"Bonjour, {nom}. J'ai bien noté votre panne, mais je ne suis pas sûr de la machine concernée. ", f"Hello, {nom}. I have noted your breakdown, but I am not sure which machine is concerned. ") + transfert)
    contrat = priority.contrat_actif(db, eq[0], maintenant().date().isoformat())
    u = priority.niveau_demande(contrat)
    stocks = parts.Stocks(db)
    cand = parts.predire(db, eq[0])
    piece = cand[0] if cand and cand[0]["ref"] else None
    opts = stocks.localiser(piece["ref"], None, eq[5]) if piece else []
    tech, avec_piece = technicien_propose(db, stocks, piece["ref"] if piece else None, eq[5])
    now = maintenant()
    ech = echeance(now, u["formule"]) if u["formule"] else None
    nom_tech = stocks.nom.get(tech)
    introuvable = t("Introuvable en stock", "Not in stock")
    cur = st.execute("insert into demandes(cree_le, client_ref, client_nom, numero, equipement_id, equipement, message, niveau, formule, echeance, piece_ref, piece_libelle, piece_ou, technicien, technicien_nom, agence) values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (now.isoformat(), client[0], client[1], n, eq[0], f"{eq[1]} {eq[2]} {eq[3]}", message.strip(), u["niveau"], u["formule"], ech.isoformat() if ech else None,
                      piece["ref"] if piece else None, piece["libelle"] if piece else None,
                      (opts[0]["lieu"] + (f" ({opts[0]['qui']})" if opts[0]["qui"] else "")) if opts else introuvable, tech, nom_tech, eq[5]))
    st.commit()
    sortie["demande"] = cur.lastrowid
    detail = t(f"Machine : {eq[1]} {eq[2]} {eq[3]}. {u['raisons'][0]}.", f"Machine: {eq[1]} {eq[2]} {eq[3]}. {u['raisons'][0]}.")
    if piece:
        detail += t(f" Pièce probable : {piece['libelle']} ({piece['frequence_pct']} % des pannes de ce type), " + (f"{opts[0]['lieu']}." if opts else "introuvable en stock."),
                    f" Likely part: {piece['libelle']} ({piece['frequence_pct']}% of breakdowns of this type), " + (f"{opts[0]['lieu']}." if opts else "not in stock."))
    detail += t(f" Technicien proposé : {nom_tech}{' (a la pièce dans son camion)' if avec_piece else ''}, à confirmer par la planificatrice. Demande n° {cur.lastrowid} visible dans le Planning.",
                f" Proposed technician: {nom_tech}{' (has the part in the van)' if avec_piece else ''}, to be confirmed by the planner. Request no. {cur.lastrowid} visible in the Planning.")
    reponse = t(f"Bonjour, {nom}. J'ai enregistré la panne de votre {eq[1].lower()}.", f"Hello, {nom}. I have logged the breakdown of your {eq[1].lower()}.")
    if ech:
        reponse += t(f" Votre contrat {u['formule']} garantit une intervention avant le {planning.date_fr(ech.isoformat())} à {ech:%H} heures {ech:%M}.",
                     f" Your {u['formule']} contract guarantees an intervention before {planning.date_fr(ech.isoformat())} at {ech:%H:%M}.")
    else:
        reponse += t(" Vous n'avez pas de contrat actif : un conseiller vous rappelle pour convenir d'un créneau.", " You have no active contract: an advisor will call you back to agree on a slot.")
    reponse += t(" La planificatrice confirmera le créneau précis.", " The planner will confirm the exact slot.")
    return fin(t("Création de la demande", "Creating the request"), "ok", detail, reponse)


EXEMPLES_EN = {"Bonjour, quand est-ce que votre technicien passe chez nous ?": "Hello, when is your technician coming to see us?",
               "Bonjour, j'ai un problème avec ma facture.": "Hello, I have a problem with my invoice.",
               "Bonjour, la vitrine réfrigérée est en panne, elle ne descend plus en dessous de 9 degrés.": "Hello, the display case is broken, it no longer gets below 9 degrees.",
               "Bonjour, la machine à glaçons ne produit plus rien.": "Hello, the ice machine no longer produces anything.",
               "Bonjour, l'armoire réfrigérée ne refroidit plus du tout.": "Hello, the fridge cabinet is not cooling at all.",
               "Bonjour, le lave-vaisselle ne démarre plus.": "Hello, the dishwasher won't start anymore.",
               "Bonjour, le four mixte est en panne, il s'arrête en cours de cuisson.": "Hello, the combi oven is broken, it stops during cooking.",
               "Bonjour, la hotte ne s'allume plus.": "Hello, the hood won't switch on anymore."}


def numeros_demo():
    db = planning.bundle()
    lib = {"statut": t("Client avec une visite prévue", "Customer with a planned visit"), "panne": t("Client Premium", "Premium customer"), "inconnu": t("Numéro inconnu", "Unknown number")}
    return [{"role": r, "numero": " ".join(n[i:i + 2] for i in range(0, len(n), 2)), "exemple": t(ex, EXEMPLES_EN.get(ex, ex)), "libelle": lib[r]}
            for r, n, ex in db.execute("select role, numero, exemple from numeros_demo order by case role when 'statut' then 1 when 'panne' then 2 else 3 end")]
