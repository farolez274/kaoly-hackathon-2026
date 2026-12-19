import { useEffect, useMemo, useRef, useState } from 'react'
import { locale, t, voix } from './i18n'
import { apiGet } from './lib.api'

type Job = {
  planif_id: string; date_prevue: string; creneau_prevu: string; agence: string; client_nom: string; type_libelle: string; statut_libelle: string
  technicien: string; technicien_nom: string | null; urgence: { niveau: string }
  equipement: { type: string; marque: string; modele: string } | null
}
const jour = (d: string) => new Date(d + 'T12:00:00').toLocaleDateString(locale(), { weekday: 'long', day: 'numeric', month: 'long' })
const synth = typeof window !== 'undefined' ? window.speechSynthesis : undefined

function Brief({ id }: { id: string }) {
  const [texte, setTexte] = useState<string | null>(null)
  const [etat, setEtat] = useState<'repos' | 'charge' | 'lit' | 'erreur'>('repos')
  const [muet, setMuet] = useState(false)
  useEffect(() => () => synth?.cancel(), [])
  const lire = (t: string) => {
    if (!synth) { setMuet(true); return }
    synth.cancel()
    const u = new SpeechSynthesisUtterance(t)
    u.lang = voix()
    u.onend = u.onerror = () => setEtat('repos')
    setEtat('lit'); synth.speak(u)
  }
  const clic = async () => {
    if (etat === 'lit') { synth?.cancel(); setEtat('repos'); return }
    if (texte) { lire(texte); return }
    setEtat('charge')
    try { const r = await apiGet<{ texte: string }>('/brief/' + id); setTexte(r.texte); lire(r.texte) } catch { setEtat('erreur') }
  }
  return (
    <div className="space-y-3">
      <button onClick={clic} disabled={etat === 'charge'} className="w-full min-h-14 rounded-2xl bg-slate-900 text-white text-lg font-medium disabled:opacity-50">
        {etat === 'charge' ? t('Chargement…', 'Loading…') : etat === 'lit' ? t('⏹ Arrêter la lecture', '⏹ Stop playback') : t('▶️ Écouter le brief', '▶️ Listen to the brief')}
      </button>
      {etat === 'erreur' && <p className="text-red-700">{t('Impossible de charger le brief. Touchez le bouton pour réessayer.', 'Unable to load the brief. Tap the button to retry.')}</p>}
      {muet && <p className="text-amber-800 text-sm">{t("La lecture audio n'est pas disponible sur cet appareil : lisez le texte ci-dessous.", 'Audio playback is not available on this device: read the text below.')}</p>}
      {texte && <p className="rounded-2xl bg-white border border-slate-200 p-4 text-lg leading-relaxed">{texte}</p>}
    </div>
  )
}

export default function Kevin() {
  const [jobs, setJobs] = useState<Job[] | null>(null)
  const [erreur, setErreur] = useState<string | null>(null)
  const [tech, setTech] = useState(localStorage.getItem('technicien') ?? '')
  const [jourChoisi, setJour] = useState('')
  const [ouvert, setOuvert] = useState<string | null>(null)
  const charge = useRef(false)
  const charger = () => { setErreur(null); setJobs(null); apiGet<{ jobs: Job[] }>('/planning').then((d) => setJobs(d.jobs)).catch((e: Error) => setErreur(e.message)) }
  useEffect(() => { if (!charge.current) { charge.current = true; charger() } }, [])

  const techs = useMemo(() => {
    const m = new Map<string, { nom: string; agence: string }>()
    jobs?.forEach((j) => j.technicien_nom && m.set(j.technicien, { nom: j.technicien_nom, agence: j.agence }))
    return [...m.entries()].sort((a, b) => a[1].agence.localeCompare(b[1].agence) || a[1].nom.localeCompare(b[1].nom))
  }, [jobs])
  const mesJobs = useMemo(() => (jobs ?? []).filter((j) => j.technicien === tech), [jobs, tech])
  const jours = [...new Set(mesJobs.map((j) => j.date_prevue))].sort()
  const jourActif = jours.includes(jourChoisi) ? jourChoisi : jours[0]
  const duJour = mesJobs.filter((j) => j.date_prevue === jourActif).sort((a, b) => a.creneau_prevu.localeCompare(b.creneau_prevu))

  if (erreur) return <div className="space-y-3"><p className="text-red-700">{t('Impossible de charger vos jobs', 'Unable to load your jobs')} : {erreur}</p><button onClick={charger} className="min-h-14 w-full rounded-2xl bg-slate-900 text-white text-lg">{t('Réessayer', 'Retry')}</button></div>
  if (!jobs) return <p className="text-slate-500 text-lg">{t("Chargement… (le premier appel peut prendre jusqu'à 1 minute)", 'Loading… (the first call can take up to 1 minute)')}</p>
  return (
    <div className="space-y-4">
      <label className="block text-lg font-medium">{t('Votre nom', 'Your name')}
        <select value={tech} onChange={(e) => { setTech(e.target.value); localStorage.setItem('technicien', e.target.value); setOuvert(null) }}
          className="mt-1 block w-full min-h-14 rounded-2xl border border-slate-300 bg-white px-3 text-lg">
          <option value="">{t('Choisissez votre nom', 'Choose your name')}</option>
          {['Gennevilliers', 'Vénissieux'].map((a) => <optgroup key={a} label={a}>{techs.filter(([, t]) => t.agence === a).map(([m, t]) => <option key={m} value={m}>{t.nom}</option>)}</optgroup>)}
        </select>
      </label>
      {tech && jours.length === 0 && <p className="text-lg">{t('Aucun job planifié pour vous.', 'No job planned for you.')}</p>}
      {jours.length > 0 && (
        <div className="flex flex-wrap gap-2" role="group" aria-label={t('Jour', 'Day')}>
          {jours.map((d) => <button key={d} onClick={() => { setJour(d); setOuvert(null) }} aria-pressed={d === jourActif} className={`min-h-12 rounded-full px-4 text-base ${d === jourActif ? 'bg-slate-900 text-white' : 'bg-white border border-slate-300'}`}>{jour(d)}</button>)}
        </div>
      )}
      <div className="space-y-3">
        {duJour.map((j) => (
          <article key={j.planif_id} className="rounded-2xl bg-white border border-slate-200 p-4 space-y-3">
            <div>
              <p className="text-sm text-slate-500">{j.creneau_prevu.replace('-', t(' à ', ' to '))} · {j.type_libelle}</p>
              <h3 className="text-xl font-semibold">{j.client_nom}</h3>
              <p className="text-slate-700">{j.equipement ? `${j.equipement.type} ${j.equipement.marque}` : t('Équipement inconnu', 'Unknown equipment')}</p>
            </div>
            {ouvert === j.planif_id ? <Brief id={j.planif_id} /> : (
              <button onClick={() => setOuvert(j.planif_id)} className="w-full min-h-14 rounded-2xl border-2 border-slate-900 text-lg font-medium">{t('Voir le brief', 'See the brief')}</button>
            )}
          </article>
        ))}
      </div>
    </div>
  )
}
