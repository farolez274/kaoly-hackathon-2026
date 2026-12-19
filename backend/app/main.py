"""Okyla — API (FastAPI) : planning, pièces, déblocages et briefs, calculés depuis data/."""
import csv
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from engine import appel, i18n, planning
from fastapi.middleware.cors import CORSMiddleware

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"

async def langue(x_lang: str = Header("fr")):
    i18n.set_lang(x_lang)  # lue par engine.i18n.t() pendant la requête


app = FastAPI(title="Okyla — API", dependencies=[Depends(langue)])
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


def _count_rows(rel: str, **kw) -> int:
    with open(DATA / rel, encoding=kw.pop("encoding", "utf-8"), newline="") as f:
        return sum(1 for _ in csv.reader(f, **kw)) - 1


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/bonjour")
def bonjour():
    """Compte réel des fichiers source (aucune valeur en dur)."""
    return {
        "message": "Bonjour Brévane",
        "clients_lyon": _count_rows("crm/clients_lyon_ebp.csv", delimiter=";", encoding="utf-8-sig"),
        "bons_lyon": _count_rows("interventions/interventions_lyon.csv", delimiter=";", encoding="utf-8-sig"),
        "interventions_paris": _count_rows("interventions/interventions_idf.csv"),
    }


class Deblocage(BaseModel):
    niveau: int | None = None  # source de pièce choisie ; par défaut la plus simple disponible


class Refus(BaseModel):
    motif: str = Field(min_length=2, max_length=200)


def _ok(fn, *a):
    try:
        return fn(*a)
    except planning.Erreur as e:
        raise HTTPException(e.code, e.message)


@app.get("/planning")
def get_planning():
    jobs, bandeau = planning.calculer()
    d = planning.demandes()
    return {"bandeau": bandeau | {"demandes": len(d)}, "jobs": [planning.public(j) for j in jobs], "demandes": d}


@app.get("/planning/{planif_id}")
def get_job(planif_id: str):
    jobs, _ = planning.calculer()
    j = next((x for x in jobs if x["planif_id"] == planif_id), None)
    if not j:
        raise HTTPException(404, "Job introuvable.")
    return planning.public(j)


@app.post("/planning/{planif_id}/debloquer")
def debloquer(planif_id: str, body: Deblocage | None = None):
    job, bandeau = _ok(planning.debloquer, planif_id, body.niveau if body else None)
    return {"job": job, "bandeau": bandeau}


@app.post("/planning/{planif_id}/refuser")
def refuser(planif_id: str, body: Refus):
    job, bandeau = _ok(planning.refuser, planif_id, body.motif)
    return {"job": job, "bandeau": bandeau}


@app.post("/planning/{planif_id}/reproposer")
def reproposer(planif_id: str):
    job, bandeau = _ok(planning.reproposer, planif_id)
    return {"job": job, "bandeau": bandeau}


@app.post("/demo/reinitialiser")
def reinitialiser():
    return {"bandeau": planning.reinitialiser()}


@app.get("/brief/{planif_id}")
def get_brief(planif_id: str):
    return _ok(planning.brief, planif_id)


class Appel(BaseModel):
    numero: str = Field(min_length=3, max_length=30)
    message: str = Field(min_length=2, max_length=500)


@app.get("/appel/numeros")
def numeros_appel():
    return appel.numeros_demo()


@app.post("/appel")
def post_appel(body: Appel):
    return appel.traiter(body.numero, body.message)
