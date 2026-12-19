import datetime as dt
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from engine import planning, priority, parts


def test_heures_ouvrees_sautent_le_weekend():
    ven, lun = dt.datetime(2026, 12, 4, 17), dt.datetime(2026, 12, 7, 9)
    assert priority.heures_attente(ven, lun, "calendaires") == 64
    assert priority.heures_attente(ven, lun, "ouvrées") == 16


def test_engagement_premium_depasse():
    job = {"date_prevue": "2026-12-02", "creneau_prevu": "10:00-12:00", "priorite": "P2"}
    u = priority.evaluer(job, {"formule": "Premium", "statut": "actif", "actif": True}, "2026-12-01 08:00:00")
    assert u["retard_h"] == 26 - 4 and u["niveau"] == "Critique"
    u = priority.evaluer(job, {"formule": "Premium", "statut": "résilié", "actif": False}, "2026-12-01 08:00:00")
    assert u["retard_h"] is None and u["niveau"] == "Normale"


def test_planning_coherent():
    jobs, b = planning.calculer()
    assert b["jobs"] == len(jobs) == 190
    assert b["en_attente_piece"] == b["peuvent_partir"] + b["a_commander"] + b["debloques"] == 43
    ordre = [j["urgence"]["cle"] for j in jobs]
    assert ordre == sorted(ordre)


def test_pas_de_double_reservation():
    jobs, _ = planning.calculer()
    db, s = planning.bundle(), None
    s = parts.Stocks(db)
    pris = {}
    for j in jobs:
        d = j["deblocage"]
        if d and d["etat"] == "propose":
            cle = d["proposition"]["cle"]; pris[cle] = pris.get(cle, 0) + 1
    for cle, n in pris.items():
        stock = s.mag.get((cle[2], cle[1])) if cle[0] == "mag" else s.veh.get((cle[1], cle[2]))
        assert n <= stock, (cle, n, stock)
