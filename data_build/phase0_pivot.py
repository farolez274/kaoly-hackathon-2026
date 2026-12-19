"""Phase 0 du pivot (Pièce Trouvée + Allô Brévane) : chaque indicateur = requête + résultat. Lit data_build/work.duckdb (python data_build/normalize.py)."""
import duckdb, pandas as pd
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 100); pd.set_option("display.max_colwidth", 60)
c = duckdb.connect("data_build/work.duckdb", read_only=True)
def Q(title, sql):
    print(f"\n=== {title}\n{sql.strip()}\n---"); df = c.execute(sql).df(); print(df.to_string(index=False)); return df

# Période : 2024-12-01 → 2026-11-30 = 2 ans → « /an » = total / 2
Q("1. Appels/an, durée moyenne, appels « statut » (motif suivi_intervention)", """
select count(*)/2 appels_an,
  round(avg(duree_s) filter(decroche='oui')) duree_moy_s_decroches,
  count(*) filter(motif='suivi_intervention')/2 statut_an,
  round(avg(duree_s) filter(decroche='oui' and motif='suivi_intervention')) duree_moy_statut_s,
  round(sum(duree_s) filter(motif='suivi_intervention')/2/3600.0) heures_statut_an,
  round(100.0*count(*) filter(motif='suivi_intervention')/count(*),1) pct_statut,
  round(100.0*count(*) filter(motif is null)/count(*),1) pct_motif_vide
from appels""")
Q("1b. Appels SAV seulement (files SAV IDF + SAV Lyon)", """
select count(*)/2 appels_an, round(avg(duree_s) filter(decroche='oui')) duree_moy_s,
 count(*) filter(motif='suivi_intervention')/2 statut_an,
 round(sum(duree_s) filter(motif='suivi_intervention')/2/3600.0) heures_statut_an,
 round(100.0*count(*) filter(motif='suivi_intervention')/count(*),1) pct_statut
from appels where file like 'SAV%'""")
Q("1c. Reconnaissance du client par le numéro (client_ref vide)", """
select round(100.0*count(*) filter(client_ref is null)/count(*),1) pct_client_ref_vide,
 round(100.0*count(*) filter(client_ref is null and decroche='oui')/count(*) filter(decroche='oui'),1) pct_vide_parmi_decroches from appels""")

Q("2. Appels perdus (decroche='non') : lundi 8-10 h vs reste", """
select case when dayofweek(date_heure)=1 and hour(date_heure) in (8,9) then 'lundi 8-10h' else 'reste' end creneau,
 count(*) appels, count(*) filter(decroche='non') perdus,
 round(100.0*count(*) filter(decroche='non')/count(*),1) pct_perdus
from appels group by 1 order by 1""")
Q("2b. Idem, files SAV uniquement + total perdus/an", """
select case when dayofweek(date_heure)=1 and hour(date_heure) in (8,9) then 'lundi 8-10h' else 'reste' end creneau,
 count(*) appels, count(*) filter(decroche='non') perdus,
 round(100.0*count(*) filter(decroche='non')/count(*),1) pct_perdus,
 count(*) filter(decroche='non')/2 perdus_par_an
from appels where file like 'SAV%' group by 1 order by 1""")
Q("2c. Perdus/an toutes files", "select count(*) filter(decroche='non')/2 perdus_an, round(100.0*count(*) filter(decroche='non')/count(*),1) pct from appels")

# 3. client perdu = appel SAV perdu, client identifié (client_ref de l'appel, ou à défaut via le numéro vu ailleurs),
#    sans appel décroché du même numéro dans les 48 h, et sans demande d'intervention du client dans les 30 jours.
Q("3. Appels SAV perdus → proxy de client perdu × valeur d'un dépannage", """
with num as (select numero_appelant, any_value(client_ref) cr from appels where client_ref is not null group by 1),
lost as (select a.*, coalesce(a.client_ref, n.cr) cli, row_number() over() id from appels a left join num n using(numero_appelant)
         where a.file like 'SAV%' and a.decroche='non'),
dem as (select client_ref, date_demande d from int_idf union all select client_ref, date_demande from int_ly),
x as (select l.id, l.cli,
  exists(select 1 from appels b where b.numero_appelant=l.numero_appelant and b.decroche='oui'
         and b.date_heure>l.date_heure and b.date_heure<=l.date_heure+interval 48 hour) rappel48,
  exists(select 1 from dem d where d.client_ref=l.cli and d.d>=l.date_heure and d.d<=l.date_heure+interval 30 day) interv30
  from lost l)
select count(*) perdus_sav, count(*) filter(cli is not null) identifies,
 count(*) filter(not rappel48) sans_rappel_48h,
 count(*) filter(not rappel48 and not interv30) sans_rappel_ni_interv_30j,
 count(*) filter(not rappel48 and not interv30 and cli is not null) idem_client_identifie,
 round(count(*) filter(not rappel48 and not interv30)/2.0) par_an
from x""")
Q("3b. Valeur moyenne d'un dépannage (factures nature='intervention', IDF ; Lyon ci-dessous)", """
select 'IDF intervention' src, round(avg(montant_ht)) ht_moyen, count(*) n from fac_idf where nature='intervention'
union all select 'IDF reparation', round(avg(montant_ht)), count(*) from fac_idf where nature='reparation'
union all select 'Lyon '||nature, round(avg(montant_ht)), count(*) from fac_ly group by nature""")

Q("4. Revisites/an et heures (trajet + site) — IDF type='revisite'", """
select count(*)/2 revisites_an, round(sum(trajet_min+duree_sur_site_min)/60.0/2) heures_an,
 round(sum(trajet_min)/60.0/2) h_trajet_an, round(sum(duree_sur_site_min)/60.0/2) h_site_an,
 round(100.0*count(*)/(select count(*) from int_idf),1) pct_des_interventions from int_idf where type='revisite'""")
Q("4b. Lyon : bons de type RETOUR (pas de trajet dans EBP : durée sur site seulement)", """
select count(*)/2 retours_an, round(sum(duree_min)/60.0/2) heures_site_an from int_ly where type='RETOUR'""")
Q("4c. Premier passage : interventions IDF qui finissent en 'piece_a_commander'", """
select count(*)/2 par_an, round(100.0*count(*)/(select count(*) from int_idf where type in ('depannage','revisite')),1) pct_des_depannages_revisites
from int_idf where resultat='piece_a_commander'""")
Q("4d. Délai médian pièce à commander → revisite (jours, IDF, via intervention_origine)", """
select count(*) n, round(median(date_diff('minute', o.debut_intervention, r.debut_intervention)/1440.0),1) mediane_j,
 round(avg(date_diff('minute', o.debut_intervention, r.debut_intervention)/1440.0),1) moyenne_j,
 round(quantile_cont(date_diff('minute', o.debut_intervention, r.debut_intervention)/1440.0,0.9),1) p90_j
from int_idf r join int_idf o on o.intervention_id=r.intervention_origine
where r.type='revisite' and o.resultat='piece_a_commander'""")

df5 = Q("5. Les 43 jobs en attente de pièce : où est la pièce ?", """
with j as (select p.*, s.site from planif p left join salaries s on s.matricule=p.technicien where statut='en_attente_piece')
select j.planif_id, j.date_prevue, j.agence, j.priorite, j.client_nom, j.technicien, j.piece_attendue,
 coalesce(sv.quantite,0) dans_camion_du_tech,
 case when j.agence='Gennevilliers' then m.stock_gennevilliers else m.stock_venissieux end mag_agence,
 case when j.agence='Gennevilliers' then m.stock_venissieux else m.stock_gennevilliers end mag_autre_agence,
 (select coalesce(sum(v.quantite),0) from stock_veh v join salaries s2 on s2.matricule=v.technicien
   where v.ref=j.piece_attendue and v.technicien<>j.technicien and s2.site=j.agence) camions_collegues_meme_agence,
 case when coalesce(sv.quantite,0)>0 then '1 camion du technicien'
  when (case when j.agence='Gennevilliers' then m.stock_gennevilliers else m.stock_venissieux end)>0 then '2 magasin de l''agence'
  when exists(select 1 from stock_veh v join salaries s2 on s2.matricule=v.technicien where v.ref=j.piece_attendue and v.quantite>0 and s2.site=j.agence and v.technicien<>j.technicien) then '3 camion d''un collègue (même agence)'
  when (case when j.agence='Gennevilliers' then m.stock_venissieux else m.stock_gennevilliers end)>0 then '4 magasin de l''autre agence'
  else '5 nulle part (à commander)' end ou
from j left join stock_mag m on m.ref=j.piece_attendue left join stock_veh sv on sv.ref=j.piece_attendue and sv.technicien=j.technicien
order by ou, date_prevue""")
print("\nRésumé :"); print(df5.groupby("ou").size().to_string())

# 6. Prédiction de la famille de pièce : (type d'équipement, marque) → famille la plus fréquente ; repli sur le type seul.
#    Apprentissage sur les 75 % premières interventions IDF (chrono), test sur les 25 % dernières.
d = c.execute("""select i.intervention_id, i.debut_intervention t, pq.type typ, pq.marque, cat.famille
 from pieces pc join int_idf i using(intervention_id) join parc pq on pq.equipement_id=i.equipement_id
 join catalogue cat on cat.ref=pc.ref_piece""").df()
cut = d.t.quantile(.75); tr, te = d[d.t <= cut], d[d.t > cut]
by_tm = tr.groupby(["typ","marque"]).famille.agg(lambda s: list(s.value_counts().index[:3])).to_dict()
by_t = tr.groupby("typ").famille.agg(lambda s: list(s.value_counts().index[:3])).to_dict()
base = tr.famille.value_counts().index[:3].tolist()
def pred(r): return by_tm.get((r.typ, r.marque)) or by_t.get(r.typ) or base
te = te.assign(p=te.apply(pred, axis=1), p_t=te.typ.map(lambda t: by_t.get(t, base)))
te["top1"] = te.apply(lambda r: r.p[0] == r.famille, axis=1); te["top3"] = te.apply(lambda r: r.famille in r.p, axis=1)
te["top1_type"] = te.apply(lambda r: r.p_t[0] == r.famille, axis=1); te["top3_type"] = te.apply(lambda r: r.famille in r.p_t, axis=1)
print(f"\n=== 6. Précision prédiction famille de pièce (train {len(tr)} lignes ≤ {cut:%Y-%m-%d}, test {len(te)} lignes)")
print(f"type+marque : top-1 {te.top1.mean():.1%}  top-3 {te.top3.mean():.1%}   |  type seul : top-1 {te.top1_type.mean():.1%}  top-3 {te.top3_type.mean():.1%}")
print(f"référence (famille la plus fréquente partout) : top-1 {(te.famille==base[0]).mean():.1%}  top-3 {te.famille.isin(base).mean():.1%}")
g = te.groupby("typ").agg(n=("top1","size"), top1=("top1","mean"), top3=("top3","mean")).round(3).sort_values("n", ascending=False)
print(g.to_string())
print("familles :", sorted(d.famille.unique()))

# 7. Délai demande → début d'intervention en P1 (dépannages IDF) par formule de contrat, vs engagement 2026
#    (conditions_contrats_2026.md : Premium 4 h ; Confort 24 h ouvrées ; Essentiel 48 h ouvrées).
#    Heures ouvrées = heures calendaires moins 48 h par week-end traversé (approximation : pas de jours fériés).
import numpy as np
d7 = c.execute("""select i.date_demande, i.debut_intervention, coalesce(ct.formule,'Hors contrat') formule
 from int_idf i left join contrats ct on ct.contrat_id=i.contrat_id
 where i.priorite='P1' and i.type='depannage' and i.debut_intervention is not null""").df()
def h_ouvrees(a, b):
    jours = (b.normalize() - a.normalize()).days
    we = jours - np.busday_count(a.date(), b.date())  # jours de week-end dans [a, b[
    return (b - a).total_seconds() / 3600 - 24 * we
d7["h_cal"] = (d7.debut_intervention - d7.date_demande).dt.total_seconds() / 3600
d7["h_ouv"] = [h_ouvrees(a, b) for a, b in zip(d7.date_demande, d7.debut_intervention)]
eng = {"Premium": ("h_cal", 4), "Confort": ("h_ouv", 24), "Essentiel": ("h_ouv", 48)}
rows = []
for f, g in d7.groupby("formule"):
    col, lim = eng.get(f, ("h_cal", None))
    rows.append({"formule": f, "n_P1": len(g), "mediane_h": round(g[col].median(), 1), "p90_h": round(g[col].quantile(.9), 1),
                 "engagement_h": lim, "pct_hors_engagement": round(100 * (g[col] > lim).mean(), 1) if lim else None})
print("\n=== 7. Délai demande -> intervention, P1 (depannages IDF), par formule vs engagement")
print(pd.DataFrame(rows).to_string(index=False))
