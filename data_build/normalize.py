import pandas as pd, duckdb, json, re, sys
import pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
D = str(ROOT / "data") + "/"
OUT = str(ROOT / "data_build" / "work.duckdb")

def frnum(v):
    if pd.isna(v) or str(v).strip() == "": return None
    try: return float(str(v).replace("\u00a0","").replace("\u202f","").replace(" ","").replace(",","."))
    except: return None
def frdate(s): return pd.to_datetime(s, dayfirst=True, format="mixed", errors="coerce")
def dur(v):
    if pd.isna(v): return None
    s=str(v).strip()
    m=re.match(r"^(\d+)h(\d*)$", s)
    if m: return int(m.group(1))*60+int(m.group(2) or 0)
    try: return int(float(s))
    except: return None

con = duckdb.connect(OUT)
def put(name, df):
    con.register("tmp", df); con.execute(f"create or replace table {name} as select * from tmp"); con.unregister("tmp")
    print(name, len(df))

r = lambda p, **k: pd.read_csv(D+p, dtype=str, keep_default_na=False, na_values=[""], **k)
L = dict(sep=";", encoding="utf-8-sig")

idf = r("interventions/interventions_idf.csv")
for c in ["trajet_min","duree_sur_site_min","nb_equipements"]: idf[c]=pd.to_numeric(idf[c])
idf["date_demande"]=pd.to_datetime(idf.date_demande); idf["debut_intervention"]=pd.to_datetime(idf.debut_intervention)
put("int_idf", idf)

ly = r("interventions/interventions_lyon.csv", **L)
ly.columns=["bon","date_demande","canal","client_ref","client","materiel","type","prio","panne","tech","date_interv","duree_raw","etat","resultat","observations","saisi_le"]
ly["date_demande"]=frdate(ly.date_demande); ly["date_interv"]=frdate(ly.date_interv); ly["saisi_le"]=frdate(ly.saisi_le)
ly["duree_min"]=ly.duree_raw.map(dur)
put("int_ly", ly)

put("planif", r("interventions/interventions_planifiees.csv"))
p = r("interventions/pieces_utilisees.csv"); p["quantite"]=pd.to_numeric(p.quantite); put("pieces", p)

f = r("finance/factures_idf_sage.csv")
for c in ["montant_ht","tva","montant_ttc","nb_relances"]: f[c]=pd.to_numeric(f[c])
for c in ["date_facture","date_echeance","date_reglement"]: f[c]=pd.to_datetime(f[c])
put("fac_idf", f)
fl = r("finance/factures_lyon_ebp.csv", **L)
fl.columns=["numero","date_facture","client_ref","nature","ref_bon","montant_ht","montant_ttc","date_echeance","date_reglement","nb_relances"]
for c in ["montant_ht","montant_ttc"]: fl[c]=fl[c].map(frnum)
fl["nb_relances"]=pd.to_numeric(fl.nb_relances)
for c in ["date_facture","date_echeance","date_reglement"]: fl[c]=frdate(fl[c])
put("fac_ly", fl)

c = r("contrats/contrats_maintenance.csv"); c["prix_annuel_ht"]=pd.to_numeric(c.prix_annuel_ht); c["nb_equipements"]=pd.to_numeric(c.nb_equipements)
for x in ["date_debut","date_fin","dernier_renouvellement"]: c[x]=pd.to_datetime(c[x])
put("contrats", c)
pq = r("parc/parc_equipements.csv"); pq["charge_kg"]=pq.charge_kg.map(frnum)
pq["date_mise_en_service"]=frdate(pq.date_mise_en_service); pq["dernier_controle_etancheite"]=frdate(pq.dernier_controle_etancheite)
put("parc", pq)
a = r("telephonie/appels_aircall.csv"); a["date_heure"]=pd.to_datetime(a.date_heure)
for x in ["attente_s","duree_s"]: a[x]=pd.to_numeric(a[x])
put("appels", a)
dv = r("commerce/devis.csv"); dv["montant_ht"]=pd.to_numeric(dv.montant_ht)
for x in ["date_demande","date_envoi","date_reponse"]: dv[x]=pd.to_datetime(dv[x])
put("devis", dv)
g = r("stock/garanties_constructeur.csv")
for x in ["montant_reclame_ht","avoir_ht"]: g[x]=pd.to_numeric(g[x])
g["date_demande"]=pd.to_datetime(g.date_demande); put("garanties", g)
cat = r("stock/catalogue_pieces.csv")
for x in ["prix_achat_ht","prix_vente_ht"]: cat[x]=pd.to_numeric(cat[x])
put("catalogue", cat)
sm = r("stock/stock_magasins.csv")
for x in ["stock_gennevilliers","stock_venissieux","seuil_reappro"]: sm[x]=pd.to_numeric(sm[x])
put("stock_mag", sm)
sv = r("stock/stock_vehicules.csv")
for x in ["quantite","quantite_cible_kit"]: sv[x]=pd.to_numeric(sv[x])
put("stock_veh", sv)
put("salaries", r("rh/salaries.csv"))
pl = r("rh/planning_techniciens.csv"); pl["date"]=pd.to_datetime(pl.date); put("planning", pl)
put("cli_idf", r("crm/clients_idf_sellsy.csv"))
cl = r("crm/clients_lyon_ebp.csv", **L); put("cli_ly", cl)
em = pd.read_json(D+"messagerie/courriels.jsonl", lines=True, dtype=False); em["pj"]=em.pieces_jointes.map(lambda x: "|".join(x) if isinstance(x,list) else ""); em=em.drop(columns=["pieces_jointes"]); put("emails", em)
put("teams", pd.read_json(D+"messagerie/teams.jsonl", lines=True, dtype=False))
