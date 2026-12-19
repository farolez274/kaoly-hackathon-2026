"""Recalcule les chiffres d'appels du pitch (stdlib seule). Usage : python pitch/calculs_standard.py"""
import csv
from datetime import datetime
from pathlib import Path

ANNEES = 2  # periode dec 2024 - nov 2026
f = Path(__file__).resolve().parent.parent / "data" / "telephonie" / "appels_aircall.csv"
rows = list(csv.DictReader(open(f, encoding="utf-8", newline="")))
n = len(rows)
dec = [r for r in rows if r["decroche"] == "oui"]
statut = [r for r in rows if r["motif"] == "suivi_intervention"]
sec_statut = sum(int(r["duree_s"]) for r in statut)

def lundi_matin(r):
    d = datetime.strptime(r["date_heure"], "%Y-%m-%d %H:%M:%S")
    return d.weekday() == 0 and d.hour in (8, 9)

lm = [r for r in rows if lundi_matin(r)]
rest = [r for r in rows if not lundi_matin(r)]
perdu = lambda L: sum(r["decroche"] == "non" for r in L)

print(f"Appels : {n} sur {ANNEES} ans = {n / ANNEES:,.0f} par an")
print(f"Duree moyenne des appels decroches : {sum(int(r['duree_s']) for r in dec) / len(dec):.0f} s")
print(f"Appels 'statut' (suivi_intervention) : {len(statut) / ANNEES:,.0f} par an, {sec_statut / ANNEES / 3600:.0f} h par an")
print(f"Appels perdus lundi 8-10 h : {100 * perdu(lm) / len(lm):.1f} % ({perdu(lm)}/{len(lm)})")
print(f"Appels perdus reste de la semaine : {100 * perdu(rest) / len(rest):.1f} % ({perdu(rest)}/{len(rest)})")
print(f"Appels perdus par an (toutes files) : {perdu(rows) / ANNEES:,.0f}")
