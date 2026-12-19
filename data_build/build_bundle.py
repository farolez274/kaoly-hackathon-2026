"""Construit data_build/bundle.sqlite depuis data/ (stdlib seulement : tourne sur Render sans pandas).
Usage : python data_build/build_bundle.py"""
import csv, sqlite3, pathlib, datetime as dt

ROOT = pathlib.Path(__file__).resolve().parent.parent
D = ROOT / "data"
OUT = ROOT / "data_build" / "bundle.sqlite"


def rows(rel, lyon=False):
    with open(D / rel, encoding="utf-8-sig" if lyon else "utf-8", newline="") as f:
        yield from csv.DictReader(f, delimiter=";" if lyon else ",")


def fr_dt(s):  # « 01/12/2024 10:59 » ou « 02/12/2024 » -> ISO ; vide si illisible
    for fmt in ("%d/%m/%Y %H:%M", "%d/%m/%Y"):
        try:
            return dt.datetime.strptime(s.strip(), fmt).isoformat(sep=" ")
        except ValueError:
            pass
    return None


def nz(v):
    return v if v not in ("", None) else None


def build(path=OUT):
    path = pathlib.Path(path)
    path.unlink(missing_ok=True)
    db = sqlite3.connect(path)
    db.executescript("""
    create table planifiees(planif_id text primary key, date_prevue, creneau_prevu, agence, client_ref, client_nom, equipement_id,
      type, priorite, technicien, statut, piece_attendue, intervention_origine, notes_dispatch);
    create table stock_magasins(ref, agence, quantite integer);
    create table stock_vehicules(technicien, ref, quantite integer);
    create table parc(equipement_id primary key, client_ref, agence, type, marque, modele, localisation, contrat_id, date_mise_en_service);
    create table contrats(contrat_id primary key, client_ref, formule, date_debut, date_fin, statut, reconduction);
    create table salaries(matricule primary key, prenom, nom, poste, site);
    create table catalogue(ref primary key, libelle, famille, marque, prix_vente_ht real);
    create table pieces_hist(intervention_id, equipement_id, date_demande, ref_piece, famille);
    create table interventions(id primary key, source, date_demande, equipement_id, client_ref, type, resultat, symptome, technicien);
    create index i_ph on pieces_hist(equipement_id); create index i_int on interventions(equipement_id);
    """)
    ins = lambda t, n, it: db.executemany(f"insert into {t} values({','.join('?'*n)})", it)

    ins("planifiees", 14, ([nz(r[k]) for k in ("planif_id", "date_prevue", "creneau_prevu", "agence", "client_ref", "client_nom", "equipement_id",
        "type", "priorite", "technicien", "statut", "piece_attendue", "intervention_origine", "notes_dispatch")]
        for r in rows("interventions/interventions_planifiees.csv")))
    ins("stock_magasins", 3, ((r["ref"], ag, int(r[col])) for r in rows("stock/stock_magasins.csv")
        for ag, col in (("Gennevilliers", "stock_gennevilliers"), ("Vénissieux", "stock_venissieux"))))
    ins("stock_vehicules", 3, ((r["technicien"], r["ref"], int(r["quantite"])) for r in rows("stock/stock_vehicules.csv")))
    ins("parc", 9, ([nz(r[k]) for k in ("equipement_id", "client_ref", "agence", "type", "marque", "modele", "localisation", "contrat_id",
        "date_mise_en_service")] for r in rows("parc/parc_equipements.csv")))
    ins("contrats", 7, ([nz(r[k]) for k in ("contrat_id", "client_ref", "formule", "date_debut", "date_fin", "statut", "reconduction")]
        for r in rows("contrats/contrats_maintenance.csv")))
    ins("salaries", 5, ([nz(r[k]) for k in ("matricule", "prenom", "nom", "poste", "site")] for r in rows("rh/salaries.csv")))
    cat = {r["ref"]: r for r in rows("stock/catalogue_pieces.csv")}
    ins("catalogue", 5, ((r["ref"], r["libelle"], r["famille"], r["marque"], float(r["prix_vente_ht"])) for r in cat.values()))

    idf = {r["intervention_id"]: r for r in rows("interventions/interventions_idf.csv")}
    ins("interventions", 9, ((r["intervention_id"], "IDF", r["date_demande"], nz(r["equipement_id"]), r["client_ref"], r["type"],
        nz(r["resultat"]), nz(r["symptome_client"]), nz(r["technicien"])) for r in idf.values()))
    ly = list(rows("interventions/interventions_lyon.csv", lyon=True))
    k = list(ly[0].keys())  # en-têtes EBP : on lit par position (cf. normalize.py)
    ins("interventions", 9, ((r[k[0]], "LYON", fr_dt(r[k[1]]), None, r[k[3]], r[k[6]], nz(r[k[13]]), nz(r[k[8]]), nz(r[k[9]])) for r in ly))
    ins("pieces_hist", 5, ((p["intervention_id"], idf[p["intervention_id"]]["equipement_id"], idf[p["intervention_id"]]["date_demande"],
        p["ref_piece"], cat[p["ref_piece"]]["famille"]) for p in rows("interventions/pieces_utilisees.csv")
        if p["intervention_id"] in idf and p["ref_piece"] in cat and idf[p["intervention_id"]]["equipement_id"]))
    db.commit()
    db.close()
    return path


if __name__ == "__main__":
    p = build()
    db = sqlite3.connect(p)
    for (t,) in db.execute("select name from sqlite_master where type='table'").fetchall():
        print(t, db.execute(f"select count(*) from {t}").fetchone()[0])
