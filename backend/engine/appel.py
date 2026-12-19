"""Allô Okyla : identification par téléphone, intention (Claude Haiku, repli par règles), décision déterministe.
L'IA ne fait QUE classer l'intention : client, priorité, pièce et technicien viennent du code et des données."""
import datetime as dt
import json
import os
import re
import unicodedata
import urllib.request

from . import parts, planning, priority

MODELE = "claude-haiku-5-5"
INTENTIONS = ("statut", "nouvelle_panne", "autre")
LIBELLE_INTENTION = {"statut": "Suivi de visite", "nouvelle_panne": "Nouvelle panne", "autre": "Autre demande"}
MOTS = {  # type d'équipement -> mots du client (sans accents)
    "Vitrine réfrigérée": ["vitrine"], "Machine à glaçons": ["glacon"], "Armoire réfrigérée": ["armoire"], "Saladette / table réfrigérée": ["saladette", "table refrigeree"],
    "Lave-vaisselle à capot": ["lave-vaisselle", "lave vaisselle", "lavevaisselle"], "Four mixte": ["four"], "Cellule de refroidissement": ["cellule"],
    "Fourneau / plaque": ["fourneau", "plaque"], "Hotte d'extraction": ["hotte"], "Groupe de condensation": ["groupe"],
    "Chambre froide positive": ["chambre froide", "chambre"], "Chambre froide négative": ["chambre froide", "chambre"]}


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
    if re.search(r"quand|quelle heure|a quelle|technicien|passe|venir|vient|rendez-vous|rdv|retard|ou en est|arrive|visite|creneau", m):
        return "statut"
    if re.search(r"panne|marche plus|marche pas|refroidit|chaud|givre|fuite|bruit|demarre|descend|s'arrete|arret|froid|disjoncte|alarme|temperature|ne s'allume|allume plus|produit plus|hs\b|casse", m):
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
        return intention_regles(message), "Règles (aucune clé IA configurée)"
    try:
        return intention_haiku(message, cle), f"Claude Haiku ({MODELE})"
    except Exception:
        return intention_regles(message), "Règles (repli : l'IA n'a pas répondu)"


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
    etapes = [{"id": "appel", "titre": "Appel reçu", "etat": "ok", "detail": f"Numéro {' '.join(n[i:i + 2] for i in range(0, len(n), 2))}. Message : « {message.strip()} »"}]
    cl = db.execute("select client_ref, nom, agence from clients where telephone=?", (n,)).fetchall() if n else []
    client = cl[0] if len(cl) == 1 else None
    if client:
        etapes.append({"id": "client", "titre": "Identification du client", "etat": "ok", "detail": f"{client[1]} ({client[0]}), reconnu par son numéro de téléphone."})
    else:
        etapes.append({"id": "client", "titre": "Identification du client", "etat": "attention",
                       "detail": "Plusieurs clients ont ce numéro : à identifier par un humain." if len(cl) > 1 else "Numéro absent du fichier clients : client à identifier par un humain."})
    intent, mode = intention(message)
    etapes.append({"id": "intention", "titre": "Compréhension de la demande", "etat": "ok", "detail": f"{LIBELLE_INTENTION[intent]}.", "mode": mode})
    sortie = {"mode_ia": mode, "intention": intent, "client": client[1] if client else None, "demande": None}

    def fin(titre, etat, detail, reponse):
        etapes.append({"id": "decision", "titre": titre, "etat": etat, "detail": detail})
        etapes.append({"id": "reponse", "titre": "Réponse à l'appelant", "etat": "ok", "detail": reponse})
        return sortie | {"etapes": etapes, "reponse": reponse}

    transfert = "Je vous transfère à un conseiller, il va vous répondre dans un instant."
    if not client:
        return fin("Transfert à un humain", "transfert", "Sans client identifié, Okyla ne crée rien et ne promet rien.",
                   "Je ne reconnais pas votre numéro. " + transfert + " Il vous demandera votre nom et votre code postal.")
    prenom_client = client[1]
    if intent == "statut":
        j = db.execute("""select planif_id, date_prevue, creneau_prevu, statut, technicien from planifiees where client_ref=?
            order by date_prevue, creneau_prevu limit 1""", (client[0],)).fetchone()
        if not j:
            return fin("Transfert à un humain", "transfert", "Aucune visite prévue trouvée pour ce client.", "Je ne trouve aucune visite prévue à votre nom. " + transfert)
        quand = f"le {planning.date_fr(j[1])}, créneau {j[2].replace('-', ' à ')}"
        reponse = f"Bonjour, {prenom_client}. Votre prochaine visite est prévue {quand}."
        if j[3] == "en_attente_piece":
            reponse += " Elle dépend de l'arrivée d'une pièce : nous vous rappelons dès qu'elle est là."
        return fin("Consultation du planning", "ok", f"Visite {j[0]} : {quand} (créneau réel du planning, aucune heure d'arrivée inventée).", reponse)
    if intent == "autre":
        return fin("Transfert à un humain", "transfert", "Ce n'est pas une panne ni un suivi de visite.", "Bonjour, " + prenom_client + ". " + transfert)
    # nouvelle panne
    eq = equipement_cite(db, client[0], message)
    if not eq:
        return fin("Transfert à un humain", "transfert", "La machine en panne n'est pas identifiable avec certitude parmi le parc du client : un humain confirmera.",
                   "Bonjour, " + prenom_client + ". J'ai bien noté votre panne, mais je ne suis pas sûr de la machine concernée. " + transfert)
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
    cur = st.execute("insert into demandes(cree_le, client_ref, client_nom, numero, equipement_id, equipement, message, niveau, formule, echeance, piece_ref, piece_libelle, piece_ou, technicien, technicien_nom, agence) values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (now.isoformat(), client[0], client[1], n, eq[0], f"{eq[1]} {eq[2]} {eq[3]}", message.strip(), u["niveau"], u["formule"], ech.isoformat() if ech else None,
                      piece["ref"] if piece else None, piece["libelle"] if piece else None,
                      (opts[0]["lieu"] + (f" ({opts[0]['qui']})" if opts[0]["qui"] else "")) if opts else "Introuvable en stock", tech, nom_tech, eq[5]))
    st.commit()
    sortie["demande"] = cur.lastrowid
    detail = f"Machine : {eq[1]} {eq[2]} {eq[3]}. {u['raisons'][0]}."
    if piece:
        detail += f" Pièce probable : {piece['libelle']} ({piece['frequence_pct']} % des pannes de ce type), " + (f"{opts[0]['lieu']}." if opts else "introuvable en stock.")
    detail += f" Technicien proposé : {nom_tech}{' (a la pièce dans son camion)' if avec_piece else ''}, à confirmer par la planificatrice. Demande n° {cur.lastrowid} visible dans le Planning."
    reponse = f"Bonjour, {prenom_client}. J'ai enregistré la panne de votre {eq[1].lower()}."
    reponse += (f" Votre contrat {u['formule']} garantit une intervention avant le {planning.date_fr(ech.isoformat())} à {ech:%H} heures {ech:%M}." if ech
                else " Vous n'avez pas de contrat actif : un conseiller vous rappelle pour convenir d'un créneau.")
    reponse += " La planificatrice confirmera le créneau précis."
    return fin("Création de la demande", "ok", detail, reponse)


def numeros_demo():
    db = planning.bundle()
    return [{"role": r, "numero": " ".join(n[i:i + 2] for i in range(0, len(n), 2)), "exemple": ex,
             "libelle": {"statut": "Client avec une visite prévue", "panne": "Client Premium", "inconnu": "Numéro inconnu"}[r]}
            for r, n, ex in db.execute("select role, numero, exemple from numeros_demo order by case role when 'statut' then 1 when 'panne' then 2 else 3 end")]
