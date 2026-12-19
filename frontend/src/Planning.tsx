import { useCallback, useEffect, useState } from 'react'
import { ApprovalRequest } from '@/components/ui/approval-request'
import { apiGet, apiPost } from './lib.api'

type Option = { niveau: number; lieu: string; qui: string | null; quantite: number; risque: 'low' | 'medium' | 'high' }
type Job = {
  planif_id: string; date_prevue: string; creneau_prevu: string; agence: string; client_nom: string; type: string; type_libelle: string
  statut: string; statut_libelle: string; priorite: string; technicien_nom: string | null; notes_dispatch: string | null
  equipement: { type: string; marque: string; modele: string; localisation: string | null } | null
  contrat: { formule: string; statut: string; actif: boolean } | null
  urgence: { niveau: string; raisons: string[]; retard_h: number | null }
  piece: { ref: string; libelle: string; source: string; candidates: { famille: string; libelle: string; frequence_pct: number; ou: string }[] } | null
  deblocage: { etat: 'propose' | 'valide' | 'impossible'; valide_le?: string; proposition: Option | null } | null
}
type Bandeau = { jobs: number; en_attente_piece: number; debloques: number; peuvent_partir: number; a_commander: number; critiques: number }

const COULEUR: Record<string, string> = { Critique: 'bg-red-100 text-red-800', Haute: 'bg-orange-100 text-orange-800', Normale: 'bg-slate-100 text-slate-700', Basse: 'bg-slate-50 text-slate-500' }
const FILTRES = [
  ['attente', 'En attente de pièce'], ['critiques', 'Critiques'], ['depannages', 'Dépannages'], ['tous', 'Tous les jobs'],
] as const
const jour = (d: string) => new Date(d + 'T12:00:00').toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long' })

function Carte({ job, onDebloquer }: { job: Job; onDebloquer: (id: string) => Promise<void> }) {
  const [refuse, setRefuse] = useState(false)
  const [erreur, setErreur] = useState<string | null>(null)
  const d = job.deblocage, o = d?.proposition
  const p = job.piece
  return (
    <article className="rounded-2xl bg-white shadow-sm border border-slate-200 p-4 space-y-3">
      <header className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="font-semibold text-lg">{job.client_nom}</h3>
          <p className="text-slate-600 text-sm">{jour(job.date_prevue)}, {job.creneau_prevu.replace('-', ' à ')} · {job.agence} · {job.technicien_nom ?? 'technicien à affecter'}</p>
        </div>
        <div className="flex gap-2 text-sm">
          <span className={`rounded-full px-2.5 py-1 font-medium ${COULEUR[job.urgence.niveau]}`}>{job.urgence.niveau}</span>
          <span className="rounded-full px-2.5 py-1 bg-slate-100 text-slate-700">{job.type_libelle}</span>
        </div>
      </header>
      <p className="text-sm text-slate-700">
        {job.equipement ? `${job.equipement.type} ${job.equipement.marque} ${job.equipement.modele}${job.equipement.localisation ? ` (${job.equipement.localisation})` : ''}` : 'Équipement inconnu'}
      </p>
      <ul className="text-sm text-slate-600 list-disc pl-5">{job.urgence.raisons.map((r) => <li key={r}>{r}</li>)}</ul>
      {p && job.statut !== 'en_attente_piece' && (
        <p className="text-sm"><b>Pièce :</b> {p.libelle} ({p.ref}) — {p.source.toLowerCase()}
          {p.candidates.length > 0 && <span className="block text-slate-500">Pièces probables : {p.candidates.map((c) => `${c.libelle} ${c.frequence_pct} % → ${c.ou}`).join(' · ')}</span>}
        </p>
      )}
      {job.statut === 'en_attente_piece' && p && d && (
        d.etat === 'impossible' ? (
          <p className="rounded-xl bg-amber-50 text-amber-900 p-3 text-sm">En attente de <b>{p.libelle}</b> ({p.ref}) : aucune pièce en stock dans les deux agences, il faut la commander.</p>
        ) : o && !refuse ? (
          <>
            <ApprovalRequest
              overline="Pièce Trouvée · proposition de déblocage"
              title={`Débloquer le retour chez ${job.client_nom}`}
              description={`${p.libelle} (${p.ref}) est disponible : ${o.lieu}${o.qui ? `, ${o.qui}` : ''}.`}
              risk={o.risque === 'high' ? 'high' : 'low'}
              warning={o.risque === 'high' ? 'La pièce est dans l\u2019autre agence : un transfert est à organiser avant le créneau.' : undefined}
              details={[
                { label: 'Pièce', value: `${p.libelle} (${p.ref})` }, { label: 'Où', value: o.lieu }, ...(o.qui ? [{ label: 'Qui', value: o.qui }] : []),
                { label: 'Technicien', value: job.technicien_nom ?? 'à affecter' }, { label: 'Créneau', value: `${jour(job.date_prevue)}, ${job.creneau_prevu.replace('-', ' à ')}` },
              ]}
              allowAlways={false}
              status={d.etat === 'valide' ? 'approved' : 'pending'}
              onApprove={() => { setErreur(null); onDebloquer(job.planif_id).catch((e: Error) => setErreur(e.message)) }}
              onDeny={() => setRefuse(true)}
            />
            {erreur && <p className="text-red-700 text-sm">{erreur}</p>}
          </>
        ) : (
          <p className="text-sm text-slate-500">Proposition refusée : le job reste en attente de pièce. <button className="underline" onClick={() => setRefuse(false)}>Revoir la proposition</button></p>
        )
      )}
      {d?.etat === 'valide' && o && (
        <p className="rounded-xl bg-green-50 text-green-900 p-3 text-sm">Déblocage validé : {p?.libelle} — {o.lieu}{o.qui ? `, ${o.qui}` : ''}. Le job peut partir.</p>
      )}
    </article>
  )
}

export default function Planning() {
  const [data, setData] = useState<{ bandeau: Bandeau; jobs: Job[] } | null>(null)
  const [erreur, setErreur] = useState<string | null>(null)
  const [filtre, setFiltre] = useState<(typeof FILTRES)[number][0]>('attente')
  const charger = useCallback(() => {
    setErreur(null); setData(null)
    apiGet<{ bandeau: Bandeau; jobs: Job[] }>('/planning').then(setData).catch((e: Error) => setErreur(e.message))
  }, [])
  useEffect(charger, [charger])

  const debloquer = async (id: string) => {
    await apiPost('/planning/' + id + '/debloquer')
    const r = await apiGet<{ bandeau: Bandeau; jobs: Job[] }>('/planning') // les réservations de stock changent d'un job à l'autre
    setData(r)
  }

  if (erreur) return <div className="space-y-3"><p className="text-red-700">Impossible de charger le planning : {erreur}</p><button onClick={charger} className="rounded-lg bg-slate-900 text-white px-4 py-2">Réessayer</button></div>
  if (!data) return <p className="text-slate-500">Chargement du planning… (le premier appel peut prendre jusqu'à 1 minute)</p>
  const { bandeau: b, jobs } = data
  const liste = jobs.filter((j) => filtre === 'tous' || (filtre === 'attente' && j.statut === 'en_attente_piece') || (filtre === 'critiques' && j.urgence.niveau === 'Critique') || (filtre === 'depannages' && j.type === 'depannage'))
  return (
    <div className="space-y-4">
      <section aria-live="polite" className="rounded-2xl bg-slate-900 text-white p-4 flex flex-wrap gap-x-8 gap-y-2">
        <p><b className="text-2xl">{b.en_attente_piece}</b> jobs en attente de pièce</p>
        <p><b className="text-2xl text-green-300">{b.peuvent_partir}</b> peuvent partir maintenant</p>
        <p><b className="text-2xl text-amber-300">{b.a_commander}</b> à commander</p>
        {b.debloques > 0 && <p><b className="text-2xl">{b.debloques}</b> débloqués</p>}
        <p><b className="text-2xl text-red-300">{b.critiques}</b> en retard sur leur engagement</p>
      </section>
      <nav className="flex flex-wrap gap-2" aria-label="Filtres">
        {FILTRES.map(([k, l]) => (
          <button key={k} onClick={() => setFiltre(k)} aria-pressed={filtre === k}
            className={`rounded-full px-4 py-2 text-sm ${filtre === k ? 'bg-slate-900 text-white' : 'bg-white border border-slate-300'}`}>{l}</button>
        ))}
        <button onClick={charger} className="rounded-full px-4 py-2 text-sm bg-white border border-slate-300 ml-auto">Actualiser</button>
      </nav>
      <p className="text-sm text-slate-500">{liste.length} job{liste.length > 1 ? 's' : ''}, du plus urgent au moins urgent (contrat actif et retard sur l'engagement).</p>
      <div className="space-y-3">{liste.map((j) => <Carte key={j.planif_id} job={j} onDebloquer={debloquer} />)}</div>
    </div>
  )
}
