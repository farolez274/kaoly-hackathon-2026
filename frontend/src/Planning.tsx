import { useCallback, useEffect, useState } from 'react'
import { ApprovalRequest } from '@/components/ui/approval-request'
import { locale, t } from './i18n'
import { apiGet, apiPost } from './lib.api'

type Option = { niveau: number; lieu: string; qui: string | null; quantite: number; risque: 'low' | 'medium' | 'high' }
type Job = {
  planif_id: string; date_prevue: string; creneau_prevu: string; agence: string; client_nom: string; type: string; type_libelle: string
  statut: string; statut_libelle: string; priorite: string; technicien_nom: string | null; notes_dispatch: string | null
  equipement: { type: string; marque: string; modele: string; localisation: string | null } | null
  contrat: { formule: string; statut: string; actif: boolean } | null
  urgence: { niveau: string; raisons: string[]; retard_h: number | null }
  piece: { ref: string; libelle: string; source: string; candidates: { famille: string; libelle: string; frequence_pct: number; ou: string }[] } | null
  deblocage: { etat: 'propose' | 'valide' | 'impossible' | 'refuse'; valide_le?: string; motif?: string; proposition: Option | null } | null
}
type Demande = { id: number; cree_le: string; client_nom: string; equipement: string; message: string; niveau: string; formule: string | null; echeance: string | null; piece_libelle: string | null; piece_ou: string | null; technicien_nom: string | null }
type Bandeau = { jobs: number; en_attente_piece: number; debloques: number; peuvent_partir: number; a_commander: number; refuses: number; critiques: number; depannages_sous_engagement: number; demandes?: number }

const COULEUR: Record<string, string> = { Critique: 'bg-red-100 text-red-800', Haute: 'bg-orange-100 text-orange-800', Normale: 'bg-slate-100 text-slate-700', Basse: 'bg-slate-50 text-slate-500' }
const filtres = () => [['attente', t('En attente de pièce', 'Waiting for a part')], ['critiques', t('Critiques', 'Critical')], ['depannages', t('Dépannages', 'Repairs')], ['tous', t('Tous les jobs', 'All jobs')]] as const
const NIVEAU: Record<string, [string, string]> = { Critique: ['Critique', 'Critical'], Haute: ['Haute', 'High'], Normale: ['Normale', 'Normal'], Basse: ['Basse', 'Low'] }
const jour = (d: string) => new Date(d + 'T12:00:00').toLocaleDateString(locale(), { weekday: 'long', day: 'numeric', month: 'long' })

const motifs = () => [t('Pièce gardée pour un autre job', 'Part kept for another job'), t('Client injoignable', 'Customer unreachable'), t('Technicien indisponible', 'Technician unavailable'), t('Autre motif', 'Other reason')]
const slot = (c: string) => c.replace('-', t(' à ', ' to '))

function Carte({ job, onDebloquer, onRefuser, onReproposer }: { job: Job; onDebloquer: (id: string) => Promise<void>; onRefuser: (id: string, motif: string) => Promise<void>; onReproposer: (id: string) => Promise<void> }) {
  const [refusant, setRefusant] = useState(false)
  const [motif, setMotif] = useState(motifs()[0])
  const [autre, setAutre] = useState('')
  const [erreur, setErreur] = useState<string | null>(null)
  const d = job.deblocage, o = d?.proposition
  const p = job.piece
  return (
    <article className="rounded-2xl bg-white shadow-sm border border-slate-200 p-4 space-y-3">
      <header className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="font-semibold text-lg">{job.client_nom}</h3>
          <p className="text-slate-600 text-sm">{jour(job.date_prevue)}, {slot(job.creneau_prevu)} · {job.agence} · {job.technicien_nom ?? t('technicien à affecter', 'technician to assign')}</p>
        </div>
        <div className="flex gap-2 text-sm">
          <span className={`rounded-full px-2.5 py-1 font-medium ${COULEUR[job.urgence.niveau]}`}>{t(...(NIVEAU[job.urgence.niveau] ?? [job.urgence.niveau, job.urgence.niveau]))}</span>
          <span className="rounded-full px-2.5 py-1 bg-slate-100 text-slate-700">{job.type_libelle}</span>
        </div>
      </header>
      <p className="text-sm text-slate-700">
        {job.equipement ? `${job.equipement.type} ${job.equipement.marque} ${job.equipement.modele}${job.equipement.localisation ? ` (${job.equipement.localisation})` : ''}` : t('Équipement inconnu', 'Unknown equipment')}
      </p>
      <ul className="text-sm text-slate-600 list-disc pl-5">{job.urgence.raisons.map((r) => <li key={r}>{r}</li>)}</ul>
      {p && job.statut !== 'en_attente_piece' && (
        <p className="text-sm"><b>{t('Pièce', 'Part')} :</b> {p.libelle} ({p.ref}) — {p.source.toLowerCase()}
          {p.candidates.length > 0 && <span className="block text-slate-500">{t('Pièces probables', 'Likely parts')} : {p.candidates.map((c) => `${c.libelle} ${c.frequence_pct} % → ${c.ou}`).join(' · ')}</span>}
        </p>
      )}
      {job.statut === 'en_attente_piece' && p && d && (
        d.etat === 'impossible' ? (
          <p className="rounded-xl bg-amber-50 text-amber-900 p-3 text-sm">{t('En attente de', 'Waiting for')} <b>{p.libelle}</b> ({p.ref}) : {t('aucune pièce en stock dans les deux agences, il faut la commander.', 'no part in stock in either branch, it must be ordered.')}</p>
        ) : o && refusant ? (
          <div className="rounded-xl bg-slate-50 border border-slate-200 p-4 space-y-3">
            <label className="block text-sm font-medium">{t('Pourquoi refuser ce déblocage ?', 'Why refuse this release?')}
              <select value={motif} onChange={(e) => setMotif(e.target.value)} className="mt-1 block w-full rounded-lg border border-slate-300 bg-white p-2">{motifs().map((m) => <option key={m}>{m}</option>)}</select>
            </label>
            {motif === motifs()[3] && <input value={autre} onChange={(e) => setAutre(e.target.value)} placeholder={t('Précisez le motif', 'Specify the reason')} className="block w-full rounded-lg border border-slate-300 p-2" />}
            <div className="flex gap-2">
              <button onClick={() => setRefusant(false)} className="rounded-full border border-slate-300 bg-white px-4 py-2 text-sm">{t('Annuler', 'Cancel')}</button>
              <button disabled={motif === motifs()[3] && autre.trim().length < 2} onClick={() => { setErreur(null); onRefuser(job.planif_id, motif === motifs()[3] ? autre.trim() : motif).then(() => setRefusant(false)).catch((e: Error) => setErreur(e.message)) }} className="rounded-full bg-slate-900 px-4 py-2 text-sm text-white disabled:opacity-40">{t('Confirmer le refus', 'Confirm refusal')}</button>
            </div>
            {erreur && <p className="text-red-700 text-sm">{erreur}</p>}
          </div>
        ) : o && d.etat !== 'refuse' ? (
          <>
            <ApprovalRequest
              overline={t("Okyla · proposition de déblocage", "Okyla · release proposal")}
              title={t(`Débloquer le retour chez ${job.client_nom}`, `Release the return visit at ${job.client_nom}`)}
              description={t(`${p.libelle} (${p.ref}) est disponible : ${o.lieu}${o.qui ? `, ${o.qui}` : ''}.`, `${p.libelle} (${p.ref}) is available: ${o.lieu}${o.qui ? `, ${o.qui}` : ''}.`)}
              risk={o.risque === 'high' ? 'high' : 'low'}
              warning={o.risque === 'high' ? t('La pièce est dans l\u2019autre agence : un transfert est à organiser avant le créneau.', 'The part is in the other branch: a transfer must be arranged before the slot.') : undefined}
              details={[
                { label: t('Pièce', 'Part'), value: `${p.libelle} (${p.ref})` }, { label: t('Où', 'Where'), value: o.lieu }, ...(o.qui ? [{ label: t('Qui', 'Who'), value: o.qui }] : []),
                { label: t('Technicien', 'Technician'), value: job.technicien_nom ?? t('à affecter', 'to assign') }, { label: t('Créneau', 'Slot'), value: `${jour(job.date_prevue)}, ${slot(job.creneau_prevu)}` },
              ]}
              allowAlways={false}
              status={d.etat === 'valide' ? 'approved' : 'pending'}
              onApprove={() => { setErreur(null); onDebloquer(job.planif_id).catch((e: Error) => setErreur(e.message)) }}
              onDeny={() => setRefusant(true)}
            />
            {erreur && <p className="text-red-700 text-sm">{erreur}</p>}
          </>
        ) : (
          <div className="text-sm text-slate-600 space-y-1">
            <p>{t('Proposition refusée', 'Proposal refused')} ({d.motif}) : {t('le job reste en attente de pièce.', 'the job stays waiting for a part.')}</p>
            <button className="underline" onClick={() => { setErreur(null); onReproposer(job.planif_id).catch((e: Error) => setErreur(e.message)) }}>{t('Reproposer le déblocage', 'Propose the release again')}</button>
            {erreur && <p className="text-red-700">{erreur}</p>}
          </div>
        )
      )}
      {d?.etat === 'valide' && o && (
        <p className="rounded-xl bg-green-50 text-green-900 p-3 text-sm">{t('Déblocage validé', 'Release approved')} : {p?.libelle} — {o.lieu}{o.qui ? `, ${o.qui}` : ''}. {t('Le job peut partir.', 'The job can go.')}</p>
      )}
    </article>
  )
}

export default function Planning() {
  const [data, setData] = useState<{ bandeau: Bandeau; jobs: Job[]; demandes: Demande[] } | null>(null)
  const [erreur, setErreur] = useState<string | null>(null)
  const [filtre, setFiltre] = useState<'attente' | 'critiques' | 'depannages' | 'tous'>('attente')
  const charger = useCallback(() => {
    setErreur(null); setData(null)
    apiGet<{ bandeau: Bandeau; jobs: Job[]; demandes: Demande[] }>('/planning').then(setData).catch((e: Error) => setErreur(e.message))
  }, [])
  useEffect(charger, [charger])

  const rafraichir = async () => setData(await apiGet<{ bandeau: Bandeau; jobs: Job[]; demandes: Demande[] }>('/planning')) // les réservations de stock changent d'un job à l'autre
  const debloquer = async (id: string) => { await apiPost('/planning/' + id + '/debloquer'); await rafraichir() }
  const refuser = async (id: string, motif: string) => { await apiPost('/planning/' + id + '/refuser', { motif }); await rafraichir() }
  const reproposer = async (id: string) => { await apiPost('/planning/' + id + '/reproposer'); await rafraichir() }
  const reinitialiser = async () => {
    if (!window.confirm(t('Effacer tous les déblocages et refus de la démo ?', 'Erase all releases, refusals and requests of the demo?'))) return
    try { await apiPost('/demo/reinitialiser'); await rafraichir() } catch (e) { setErreur((e as Error).message) }
  }

  if (erreur) return <div className="space-y-3"><p className="text-red-700">{t('Impossible de charger le planning', 'Unable to load the planning')} : {erreur}</p><button onClick={charger} className="rounded-lg bg-slate-900 text-white px-4 py-2">{t('Réessayer', 'Retry')}</button></div>
  if (!data) return <p className="text-slate-500">{t("Chargement du planning… (le premier appel peut prendre jusqu'à 1 minute)", 'Loading the planning… (the first call can take up to 1 minute)')}</p>
  const { bandeau: b, jobs, demandes } = data
  const liste = jobs.filter((j) => filtre === 'tous' || (filtre === 'attente' && j.statut === 'en_attente_piece') || (filtre === 'critiques' && j.urgence.niveau === 'Critique') || (filtre === 'depannages' && j.type === 'depannage'))
  return (
    <div className="space-y-4">
      <section aria-live="polite" className="rounded-2xl bg-slate-900 text-white p-4 flex flex-wrap gap-x-8 gap-y-2">
        <p><b className="text-2xl">{b.en_attente_piece}</b> {t('jobs en attente de pièce', 'jobs waiting for a part')}</p>
        <p><b className="text-2xl text-green-300">{b.peuvent_partir}</b> {t('peuvent partir maintenant', 'can go now')}</p>
        <p><b className="text-2xl text-amber-300">{b.a_commander}</b> {t('à commander', 'to order')}</p>
        {b.debloques > 0 && <p><b className="text-2xl">{b.debloques}</b> {t('débloqués', 'released')}</p>}
        {b.refuses > 0 && <p><b className="text-2xl">{b.refuses}</b> {t('refusés', 'refused')}</p>}
        <p><b className="text-2xl text-sky-300">{b.depannages_sous_engagement}</b> {t('dépannages sous engagement de délai', 'repairs under a delay commitment')}</p>
        {b.critiques > 0 && <p><b className="text-2xl text-red-300">{b.critiques}</b> {t('en retard sur leur engagement', 'late on their commitment')}</p>}
      </section>
      {demandes.length > 0 && (
        <section className="space-y-2 rounded-2xl border-2 border-sky-300 bg-sky-50 p-4">
          <h2 className="font-semibold">{t('Demandes créées par Allô Okyla, à planifier', 'Requests created by Hello Okyla, to be scheduled')} ({demandes.length})</h2>
          {demandes.map((d) => (
            <article key={d.id} className="rounded-xl bg-white p-3 text-sm space-y-1">
              <p className="font-semibold">{d.client_nom} · {d.equipement} <span className="ml-1 rounded-full bg-slate-100 px-2 py-0.5 font-normal">{t(...(NIVEAU[d.niveau] ?? [d.niveau, d.niveau]))}</span></p>
              <p className="text-slate-600">« {d.message} »</p>
              <p>{d.formule ? t(`Contrat ${d.formule} : intervention garantie avant le`, `${d.formule} contract: intervention guaranteed before`) + ` ${new Date(d.echeance!).toLocaleString(locale(), { weekday: 'long', day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' })}.` : t('Client sans contrat actif : aucun engagement de délai.', 'Customer without an active contract: no delay commitment.')}</p>
              <p>{t('Pièce probable', 'Likely part')} : {d.piece_libelle ?? t('inconnue', 'unknown')} — {d.piece_ou}. {t('Technicien proposé', 'Proposed technician')} : {d.technicien_nom ?? t('à choisir', 'to choose')} ({t('à confirmer', 'to be confirmed')}).</p>
            </article>
          ))}
        </section>
      )}
      <nav className="flex flex-wrap gap-2" aria-label="Filtres">
        {filtres().map(([k, l]) => (
          <button key={k} onClick={() => setFiltre(k)} aria-pressed={filtre === k}
            className={`rounded-full px-4 py-2 text-sm ${filtre === k ? 'bg-slate-900 text-white' : 'bg-white border border-slate-300'}`}>{l}</button>
        ))}
        <button onClick={charger} className="rounded-full px-4 py-2 text-sm bg-white border border-slate-300 ml-auto">{t('Actualiser', 'Refresh')}</button>
      </nav>
      <p className="text-sm text-slate-500">{liste.length} job{liste.length > 1 ? 's' : ''}, {t("du plus urgent au moins urgent (contrat actif et retard sur l'engagement).", 'from most to least urgent (active contract and delay against the commitment).')}</p>
      <p className="text-xs text-slate-500">{t('Retard sur engagement : calculable seulement pour les dépannages dont la date de demande est connue ; les demandes des dépannages du 1er au 5 décembre ne sont pas dans les données.', 'Delay against commitment: computable only for repairs whose request date is known; the requests of the December 1-5 repairs are not in the data.')}</p>
      <div className="space-y-3">{liste.map((j) => <Carte key={j.planif_id} job={j} onDebloquer={debloquer} onRefuser={refuser} onReproposer={reproposer} />)}</div>
      <footer className="pt-4 text-center"><button onClick={reinitialiser} className="text-xs text-slate-400 underline">{t('Réinitialiser la démo', 'Reset the demo')}</button></footer>
    </div>
  )
}
