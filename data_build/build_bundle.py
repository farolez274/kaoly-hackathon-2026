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


def tel(v):
    d = "".join(c for c in (v or "") if c.isdigit())
    return ("0" + d[2:]) if d.startswith("33") else d


EXEMPLES = {"Vitrine réfrigérée": "Bonjour, la vitrine réfrigérée est en panne, elle ne descend plus en dessous de 9 degrés.",
            "Machine à glaçons": "Bonjour, la machine à glaçons ne produit plus rien.", "Armoire réfrigérée": "Bonjour, l'armoire réfrigérée ne refroidit plus du tout.",
            "Lave-vaisselle à capot": "Bonjour, le lave-vaisselle ne démarre plus.", "Four mixte": "Bonjour, le four mixte est en panne, il s'arrête en cours de cuisson.",
            "Hotte d'extraction": "Bonjour, la hotte ne s'allume plus."}


def numeros_demo(db):
    """3 vrais numéros de la base : un client avec un job prévu, un client Premium sans job (nouvelle panne), un numéro inconnu du CRM."""
    uniq = {t for (t,) in db.execute("select telephone from clients group by 1 having count(*)=1")}
    job = db.execute("""select c.telephone, c.client_ref from planifiees p join clients c using(client_ref)
        where p.type='depannage' and p.statut in ('planifiee','en_cours') and c.telephone<>'' order by p.date_prevue, p.creneau_prevu, p.planif_id""").fetchall()
    n1 = next(x for x in job if x[0] in uniq)
    prem = db.execute("""select c.telephone, c.client_ref, group_concat(p.type, '|') from contrats ct join clients c using(client_ref) join parc p on p.contrat_id=ct.contrat_id
        where ct.formule='Premium' and ct.statut='actif' and c.agence='Gennevilliers' and c.telephone<>''
        and c.client_ref not in (select client_ref from planifiees) group by c.client_ref order by c.client_ref""").fetchall()
    ok = lambda x: [t for t in x[2].split("|") if t in EXEMPLES and x[2].split("|").count(t) == 1]  # type cité = une seule machine : pas d'ambiguïté
    n2 = next(x for x in prem if x[0] in uniq and ok(x))
    typ = ok(n2)[0]
    connus = {t for (t,) in db.execute("select telephone from clients")}
    n3 = next(tel(r["numero_appelant"]) for r in rows("telephonie/appels_aircall.csv") if not r["client_ref"] and tel(r["numero_appelant"]) not in connus)
    db.executemany("insert into numeros_demo values(?,?,?,?)", [
        ("statut", n1[0], n1[1], "Bonjour, quand est-ce que votre technicien passe chez nous ?"),
        ("panne", n2[0], n2[1], EXEMPLES[typ]),
        ("inconnu", n3, None, "Bonjour, j'ai un problème avec ma facture.")])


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
    create table clients(client_ref primary key, nom, telephone, agence);
    create table numeros_demo(role, numero, client_ref, exemple);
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
    # clients : téléphone normalisé (chiffres, 0 initial) ; Sellsy = IDF, EBP = Lyon
    ins("clients", 4, [(r["id_client"], r["raison_sociale"], tel(r["telephone"]), "Gennevilliers") for r in rows("crm/clients_idf_sellsy.csv")])
    ins("clients", 4, [(r["Code"], r["Nom"], tel(r["Tél"]), "Vénissieux") for r in rows("crm/clients_lyon_ebp.csv", lyon=True)])
    numeros_demo(db)
    db.commit()
    db.close()
    return path


if __name__ == "__main__":
    p = build()
    db = sqlite3.connect(p)
    for (t,) in db.execute("select name from sqlite_master where type='table'").fetchall():
        print(t, db.execute(f"select count(*) from {t}").fetchone()[0])
