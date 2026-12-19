import pathlib, sys
import pytest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from engine import appel, planning


@pytest.fixture(autouse=True)
def sans_cle_ia_et_etat_propre(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    planning.reinitialiser()
    yield
    planning.reinitialiser()


def num(role):
    n = next(x for x in appel.numeros_demo() if x["role"] == role)
    return n["numero"], n["exemple"]


def test_statut_donne_le_vrai_creneau():
    r = appel.traiter(*num("statut"))
    assert r["intention"] == "statut" and "Règles" in r["mode_ia"]
    db = planning.bundle()
    creneau = db.execute("select creneau_prevu from planifiees p join numeros_demo n on n.client_ref=p.client_ref where n.role='statut' order by date_prevue, creneau_prevu").fetchone()[0]
    assert creneau.replace("-", " à ") in r["reponse"] and r["demande"] is None


def test_nouvelle_panne_cree_une_demande_visible_dans_le_planning():
    r = appel.traiter(*num("panne"))
    assert r["intention"] == "nouvelle_panne" and r["demande"]
    d = planning.demandes()
    assert len(d) == 1 and d[0]["niveau"] in ("Haute", "Normale") and d[0]["piece_ref"] and d[0]["technicien"]
    assert d[0]["formule"] is None or d[0]["echeance"]
    assert planning.reinitialiser()["jobs"] == 190 and planning.demandes() == []


def test_numero_inconnu_et_message_autre_vont_a_un_humain():
    r = appel.traiter(*num("inconnu"))
    assert "transfère" in r["reponse"] and r["demande"] is None and r["client"] is None
    r = appel.traiter(num("panne")[0], "Bonjour, j'ai une question sur ma facture.")
    assert r["intention"] == "autre" and "transfère" in r["reponse"] and planning.demandes() == []


def test_panne_sans_machine_certaine_va_a_un_humain():
    r = appel.traiter(num("panne")[0], "Bonjour, quelque chose est en panne chez nous.")
    assert r["intention"] == "nouvelle_panne" and "transfère" in r["reponse"] and planning.demandes() == []


def test_api_repond_dans_la_langue_demandee():
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    n = {x["role"]: x for x in c.get("/appel/numeros", headers={"x-lang": "en"}).json()}
    assert n["panne"]["libelle"] == "Premium customer" and n["panne"]["exemple"].startswith("Hello")
    r = c.post("/appel", json={"numero": n["statut"]["numero"], "message": n["statut"]["exemple"]}, headers={"x-lang": "en"}).json()
    assert r["intention"] == "statut" and "Your next visit is planned" in r["reponse"]
    r = c.post("/appel", json={"numero": n["statut"]["numero"], "message": "Bonjour, quand passe le technicien ?"}).json()
    assert "Votre prochaine visite" in r["reponse"]
    assert c.get("/planning", headers={"x-lang": "en"}).json()["jobs"][0]["type_libelle"] in ("Repair", "Return visit (part)", "Preventive visit")
    c.post("/demo/reinitialiser")
