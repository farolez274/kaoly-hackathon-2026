import duckdb, pandas as pd, numpy as np, math
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[3]  # archive/bon-parle/data_build/ -> racine
con = duckdb.connect(str(ROOT / "data_build" / "work.duckdb"), read_only=True)
I = con.execute("select * from int_ly").df()
F = con.execute("select * from fac_ly where nature='INTERVENTION'").df()
C = con.execute("select * from contrats").df()
P = con.execute("select p.intervention_id, sum(p.quantite*c.prix_vente_ht) parts from pieces p join catalogue c on c.ref=p.ref_piece group by 1").df()

# contract active at intervention date
C["date_fin2"] = C.date_fin.fillna(pd.Timestamp("2099-01-01"))
def ct_for(row):
    cc = C[(C.client_ref == row.client_ref) & (C.date_debut <= row.date_interv) & (C.date_fin2 >= row.date_interv)]
    if len(cc)==0: return None
    return cc.sort_values("prix_annuel_ht").iloc[-1].formule
I["formule"] = [ct_for(r) for r in I.itertuples()]
I = I.merge(P, left_on="bon", right_on="intervention_id", how="left")

# invoice linking: direct ref_bon, else nearest unlinked invoice same client within 0..60d
direct = F[F.ref_bon.notna()].set_index("ref_bon").montant_ht
I["billed_direct"] = I.bon.map(direct)
un = F[F.ref_bon.isna()].copy(); un["used"]=False
billed_fuzzy = {}
for r in I[I.billed_direct.isna() & I.date_interv.notna()].sort_values("date_interv").itertuples():
    c = un[(~un.used) & (un.client_ref==r.client_ref) & (un.date_facture>=r.date_interv) & (un.date_facture<=r.date_interv+pd.Timedelta(days=60))]
    if len(c):
        j = c.date_facture.idxmin(); un.at[j,"used"]=True; billed_fuzzy[r.bon]=un.at[j,"montant_ht"]
I["billed_fuzzy"] = I.bon.map(billed_fuzzy)
I["billed"] = I.billed_direct.fillna(I.billed_fuzzy)
print("unlinked invoices matched:", un.used.sum(), "/", len(un))

def expected(r):
    f = None if pd.isna(r.formule) else r.formule; parts = 0 if pd.isna(r.parts) else r.parts
    d = r.duree_min if not pd.isna(r.duree_min) else 60
    lab = 86*max(1, math.ceil(d/30)/2)
    if r.etat=="CLIENT ABSENT": return 0 if f is not None else 69
    if r.etat!="TERMINEE": return 0
    if r.type=="DEP":
        if f is None: return 69+lab+parts
        if f=="Essentiel": return lab+parts
        if f=="Confort": return parts
        return 0
    if r.type=="RETOUR":
        if f is None: return lab+parts
        if f in ("Essentiel","Confort"): return parts
        return 0
    if r.type=="CTRL FLUIDE": return 0 if f is not None else 135
    return 0
I["expected"] = I.apply(expected, axis=1)
I["seg"] = np.where(I.formule.isna(), "hors contrat", I.formule)
I["should_bill"] = I.expected>0
I["is_billed"] = I.billed.notna()
g = I[I.etat.isin(["TERMINEE","CLIENT ABSENT"])].groupby(["type","seg","should_bill","is_billed"]).agg(n=("bon","size"), exp=("expected","sum"), billed=("billed","sum")).reset_index()
print(g.to_string())
miss = I[I.should_bill & ~I.is_billed]
print("\nLYON should-bill but NOT billed:", len(miss), "expected €", round(miss.expected.sum()))
wrong = I[(~I.should_bill) & I.is_billed]
print("LYON billed but should NOT (contract customers / errors):", len(wrong), "€", round(wrong.billed.sum()))
print(wrong.groupby(["type","seg"]).size())
print("\nby year-month missing:"); print(miss.groupby(miss.date_interv.dt.to_period("Q")).agg(n=("bon","size"), eur=("expected","sum")))
print("\nby tech missing rate:")
t = I[I.should_bill].groupby("tech").agg(n=("bon","size"), miss=("is_billed", lambda s:(~s).sum()))
t["pct"]=(t.miss/t.n*100).round(1); print(t.sort_values("pct", ascending=False).head(25).to_string())
I.to_pickle(str(ROOT / "data_build" / "lyon_billing.pkl"))
