"""Bon Parlé — API (FastAPI). Phase 0 : santé + « Bonjour Brévane » calculé depuis data/."""
import csv
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"

app = FastAPI(title="Bon Parlé — API Brévane")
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
