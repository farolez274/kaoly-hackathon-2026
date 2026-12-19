"""Pièces : prédiction (fréquences marque + type + historique de l'équipement) et localisation (camion → magasin → collègue → autre agence).
Déterministe : aucun appel IA, chaque proposition porte sa fréquence."""
from collections import Counter

from .i18n import t

AGENCES = ("Gennevilliers", "Vénissieux")


_HIST = {}


def _historique(db):
    """Fréquences de l'historique, calculées une seule fois (le bundle est figé) : l'API reste rapide sur Render gratuit."""
    if not _HIST:
        rows = db.execute("select ph.equipement_id, ph.famille, ph.ref_piece, p.type, p.marque from pieces_hist ph join parc p using(equipement_id)").fetchall()
        _HIST.update(type_fam={}, eq_fam={}, ref_tm={}, ref_t={})
        for eq, fam, ref, typ, marque in rows:
            for d, k in ((_HIST["type_fam"], (typ, fam)), (_HIST["eq_fam"], (eq, fam)), (_HIST["ref_tm"], (fam, typ, marque, ref)), (_HIST["ref_t"], (fam, typ, ref))):
                d[k] = d.get(k, 0) + 1
    return _HIST


def predire(db, equipement_id, k=3):
    """Top-k familles de pièces pour un équipement, avec la référence la plus fréquente de chaque famille."""
    eq = db.execute("select type, marque from parc where equipement_id=?", (equipement_id,)).fetchone()
    if not eq:
        return []
    typ, marque = eq
    h = _historique(db)
    score = Counter()
    for (t, fam), n in h["type_fam"].items():
        if t == typ:
            score[fam] += n
    for (e, fam), n in h["eq_fam"].items():
        if e == equipement_id:
            score[fam] += 3 * n  # l'historique de la machine pèse 3 fois plus que celui du type
    total = sum(score.values())
    out = []
    for fam, sc in score.most_common(k):
        cands = Counter({r: n for (f, t, m, r), n in h["ref_tm"].items() if f == fam and t == typ and m == marque}) or \
            Counter({r: n for (f, t, r), n in h["ref_t"].items() if f == fam and t == typ})
        ref = cands.most_common(1)[0][0] if cands else None
        lib = db.execute("select libelle from catalogue where ref=?", (ref,)).fetchone() if ref else None
        out.append({"famille": fam, "ref": ref, "libelle": lib[0] if lib else None, "frequence_pct": round(100 * sc / total)})
    return out


class Stocks:
    """Stocks en mémoire, avec réservation : deux jobs ne se partagent pas la dernière pièce."""

    def __init__(self, db):
        self.mag = {(r, a): q for r, a, q in db.execute("select ref, agence, quantite from stock_magasins")}
        self.veh = {(t, r): q for t, r, q in db.execute("select technicien, ref, quantite from stock_vehicules")}
        self.veh_ref = {}
        for (t, r) in sorted(self.veh):
            self.veh_ref.setdefault(r, []).append(t)
        self.site = dict(db.execute("select matricule, site from salaries"))
        self.nom = {m: f"{p} {n}" for m, p, n in db.execute("select matricule, prenom, nom from salaries")}

    def localiser(self, ref, technicien, agence):
        """Options disponibles, de la plus simple à la plus lourde. niveau : 1 camion du technicien, 2 magasin de l'agence,
        3 camion d'un collègue (même agence), 4 autre agence."""
        autre = next(a for a in AGENCES if a != agence)
        o = []
        if self.veh.get((technicien, ref), 0) > 0:
            o.append({"niveau": 1, "lieu": t("Camion du technicien", "Technician's van"), "qui": self.nom.get(technicien), "cle": ("veh", technicien, ref), "agence": agence, "risque": "low"})
        if self.mag.get((ref, agence), 0) > 0:
            o.append({"niveau": 2, "lieu": t(f"Magasin {agence}", f"{agence} store"), "qui": None, "cle": ("mag", agence, ref), "agence": agence, "risque": "low"})
        for tv in self.veh_ref.get(ref, []):
            if self.veh[(tv, ref)] > 0 and tv != technicien and self.site.get(tv) == agence:
                o.append({"niveau": 3, "lieu": t("Camion d'un collègue (même agence)", "A colleague's van (same branch)"), "qui": self.nom.get(tv), "cle": ("veh", tv, ref), "agence": agence, "risque": "medium"})
        if self.mag.get((ref, autre), 0) > 0:
            o.append({"niveau": 4, "lieu": t(f"Magasin {autre} (autre agence)", f"{autre} store (other branch)"), "qui": None, "cle": ("mag", autre, ref), "agence": autre, "risque": "high"})
        for tv in self.veh_ref.get(ref, []):
            if self.veh[(tv, ref)] > 0 and self.site.get(tv) == autre:
                o.append({"niveau": 4, "lieu": t(f"Camion d'un technicien de {autre} (autre agence)", f"Van of a {autre} technician (other branch)"), "qui": self.nom.get(tv), "cle": ("veh", tv, ref), "agence": autre, "risque": "high"})
        for x in o:
            c = x["cle"]
            x["quantite"] = self.mag.get((c[2], c[1])) if c[0] == "mag" else self.veh.get((c[1], c[2]))
        return o

    def reserver(self, option):
        c = option["cle"]
        d, k = (self.mag, (c[2], c[1])) if c[0] == "mag" else (self.veh, (c[1], c[2]))
        d[k] -= 1
