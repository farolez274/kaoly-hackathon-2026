"""Phase 0 — vérification des chiffres clés du rapport contre data/.
Prérequis : python data_build/normalize.py && python archive/bon-parle/data_build/lyon_billing.py
Date de référence du jeu de données : 2026-12-01 (dernier e-mail / planning live)."""
import pathlib, duckdb, pandas as pd
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
ROOT = pathlib.Path(__file__).resolve().parent.parent
c = duckdb.connect(str(ROOT / "data_build" / "work.duckdb"), read_only=True)
REF = "2026-12-01"
def q(title, sql):
    print(f"\n=== {title}\n{sql.strip()}\n---"); print(c.execute(sql).df().to_string())

q("1. Paris hors contrat : non facturé papier vs app", r"""
with b as (select intervention_id, sum(montant_ht) ht from fac_idf where intervention_id is not null group by 1)
select i.rapport, count(*) n, sum((b.ht is null)::int) non_factures, round(avg((b.ht is null)::int)*100,1) pct
from int_idf i left join b using(intervention_id)
where i.contrat_id is null and i.statut in ('terminee','client_absent') and i.type in ('depannage','revisite','controle_etancheite')
group by 1 order by 1""")

L = pd.read_pickle(ROOT / "data_build" / "lyon_billing.pkl")
miss = L[L.should_bill & ~L.is_billed]; wrong = L[(~L.should_bill) & L.is_billed]
ref = pd.Timestamp(REF)
recov = miss[miss.date_interv >= ref - pd.Timedelta(weeks=6)]
print("\n=== 2-3. Lyon (data_build/lyon_billing.py : règles contrats 2026 appliquées bon par bon)")
print(f"non facturés alors que facturables : {len(miss)} bons, {miss.expected.sum():,.0f} € attendus")
print(f"facturés à tort (contrat couvrant)  : {len(wrong)} bons, {wrong.billed.sum():,.0f} € facturés")
print(wrong.groupby(['type','seg']).size().to_string())
print(f"encore rattrapables (< 6 semaines au {REF}) : {len(recov)} bons, {recov.expected.sum():,.0f} €")

q("4. Contrats à reconduction expresse, échéance déc. 2026 → fév. 2027, sans proposition envoyée", rf"""
with m as (select regexp_extract(objet,'(CT-[A-Z]+-\d+)',1) ct,
             try_strptime(regexp_extract(corps,'échéance le (\d\d/\d\d/\d{{4}})',1),'%d/%m/%Y')::date ech
           from emails where boite like 'contrats@%' and objet like '%CT-%'),
e as (select contrat_id, formule, prix_annuel_ht, (coalesce(dernier_renouvellement, date_debut) + interval 12 month)::date due
      from contrats where reconduction='expresse' and statut='actif')
select count(*) n, sum(prix_annuel_ht) eur_an, min(due) premiere, max(due) derniere,
       sum((due='{REF}')::int) echeance_au_1er_dec
from e where due between '{REF}' and '2027-02-28'
  and not exists (select 1 from m where m.ct=e.contrat_id and m.ech=e.due)""")

q("5. Garanties constructeur : remplacements éligibles vs réclamés", rf"""
create temp table iv as select intervention_id iid, equipement_id eq, debut_intervention::date d from int_idf
  union all select bon, case when materiel like 'EQ-%' then materiel end, date_interv::date from int_ly;
create temp table elig as
select p.intervention_id, iv.d, p.ref_piece, c.prix_achat_ht*p.quantite+65 eur
from pieces p join iv on iv.iid=p.intervention_id join parc pq on pq.equipement_id=iv.eq join catalogue c on c.ref=p.ref_piece
where iv.d <= pq.date_mise_en_service + to_months(case when pq.marque in ('Polarys','Glacéo','Vulcane') then 24 else 12 end)
  and split_part(p.ref_piece,'-',1) not in ('FLUID','FILTR','JOINT','SONDE','THERM','CONTA','CONDO');
select count(*) eligibles, sum((intervention_id in (select intervention_id from garanties))::int) reclames,
       round(sum(eur)) eur_reclamables,
       sum((intervention_id not in (select intervention_id from garanties) and d >= date '{REF}' - 60)::int) non_reclames_encore_dans_60j,
       round(sum(case when intervention_id not in (select intervention_id from garanties) and d >= date '{REF}' - 60 then eur end)) eur_dans_60j
from elig""")

q("6. Jobs 'en attente pièce' (planning live) : où est la pièce maintenant ?", r"""
select case when (agence='Gennevilliers' and m.stock_gennevilliers>0) or (agence='Vénissieux' and m.stock_venissieux>0) then '1 magasin du site'
 when exists(select 1 from stock_veh sv join salaries s on s.matricule=sv.technicien where sv.ref=p.piece_attendue and sv.quantite>0 and s.site=p.agence) then '2 camion d''un collègue (même site)'
 when (m.stock_gennevilliers+m.stock_venissieux)>0 then '3 magasin de l''autre site'
 else '4 nulle part' end ou, count(*) n
from planif p left join stock_mag m on m.ref=p.piece_attendue where p.statut='en_attente_piece' group by 1 order by 1""")
