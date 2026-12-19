"""Pièces : prédiction (fréquences marque + type + historique de l'équipement) et localisation (camion → magasin → collègue → autre agence).
Déterministe : aucun appel IA, chaque proposition porte sa fréquence."""
from collections import Counter

AGENCES = ("Gennevilliers", "Vénissieux")


def predire(db, equipement_id, k=3):
    """Top-k familles de pièces pour un équipement, avec la référence la plus fréquente de chaque famille."""
    eq = db.execute("select type, marque from parc where equipement_id=?", (equipement_id,)).fetchone()
    if not eq:
        return []
    typ, marque = eq
    score = Counter()
    for fam, n in db.execute("select ph.famille, count(*) from pieces_hist ph join parc p using(equipement_id) where p.type=? group by 1", (typ,)):
        score[fam] += n
    for fam, n in db.execute("select famille, count(*) from pieces_hist where equipement_id=? group by 1", (equipement_id,)):
        score[fam] += 3 * n  # l'historique de la machine pèse 3 fois plus que celui du type
    total = sum(score.values())
    out = []
    for fam, s in score.most_common(k):
        ref = db.execute("""select ph.ref_piece, count(*) n from pieces_hist ph join parc p using(equipement_id)
            where ph.famille=? and p.type=? and p.marque=? group by 1 order by n desc limit 1""", (fam, typ, marque)).fetchone() \
            or db.execute("""select ph.ref_piece, count(*) n from pieces_hist ph join parc p using(equipement_id)
            where ph.famille=? and p.type=? group by 1 order by n desc limit 1""", (fam, typ)).fetchone()
        lib = db.execute("select libelle from catalogue where ref=?", (ref[0],)).fetchone() if ref else None
        out.append({"famille": fam, "ref": ref[0] if ref else None, "libelle": lib[0] if lib else None, "frequence_pct": round(100 * s / total)})
    return out


class Stocks:
    """Stocks en mémoire, avec réservation : deux jobs ne se partagent pas la dernière pièce."""

    def __init__(self, db):
        self.mag = {(r, a): q for r, a, q in db.execute("select ref, agence, quantite from stock_magasins")}
        self.veh = {(t, r): q for t, r, q in db.execute("select technicien, ref, quantite from stock_vehicules")}
        self.site = dict(db.execute("select matricule, site from salaries"))
        self.nom = {m: f"{p} {n}" for m, p, n in db.execute("select matricule, prenom, nom from salaries")}

    def localiser(self, ref, technicien, agence):
        """Options disponibles, de la plus simple à la plus lourde. niveau : 1 camion du technicien, 2 magasin de l'agence,
        3 camion d'un collègue (même agence), 4 autre agence."""
        autre = next(a for a in AGENCES if a != agence)
        o = []
        if self.veh.get((technicien, ref), 0) > 0:
            o.append({"niveau": 1, "lieu": "Camion du technicien", "qui": self.nom.get(technicien), "cle": ("veh", technicien, ref), "agence": agence, "risque": "low"})
        if self.mag.get((ref, agence), 0) > 0:
            o.append({"niveau": 2, "lieu": f"Magasin {agence}", "qui": None, "cle": ("mag", agence, ref), "agence": agence, "risque": "low"})
        for (t, r), q in sorted(self.veh.items()):
            if r == ref and q > 0 and t != technicien and self.site.get(t) == agence:
                o.append({"niveau": 3, "lieu": "Camion d'un collègue (même agence)", "qui": self.nom.get(t), "cle": ("veh", t, ref), "agence": agence, "risque": "medium"})
        if self.mag.get((ref, autre), 0) > 0:
            o.append({"niveau": 4, "lieu": f"Magasin {autre} (autre agence)", "qui": None, "cle": ("mag", autre, ref), "agence": autre, "risque": "high"})
        for (t, r), q in sorted(self.veh.items()):
            if r == ref and q > 0 and self.site.get(t) == autre:
                o.append({"niveau": 4, "lieu": f"Camion d'un technicien de {autre} (autre agence)", "qui": self.nom.get(t), "cle": ("veh", t, ref), "agence": autre, "risque": "high"})
        for x in o:
            c = x["cle"]
            x["quantite"] = self.mag.get((c[2], c[1])) if c[0] == "mag" else self.veh.get((c[1], c[2]))
        return o

    def reserver(self, option):
        c = option["cle"]
        d, k = (self.mag, (c[2], c[1])) if c[0] == "mag" else (self.veh, (c[1], c[2]))
        d[k] -= 1
