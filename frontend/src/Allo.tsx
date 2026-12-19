import { useEffect, useRef, useState } from 'react'
import { t, voix } from './i18n'
import { apiGet, apiPost } from './lib.api'

type Numero = { role: string; numero: string; exemple: string; libelle: string }
type Etape = { id: string; titre: string; etat: 'ok' | 'attention' | 'transfert'; detail: string; mode?: string }
type Resultat = { etapes: Etape[]; reponse: string; mode_ia: string; demande: number | null }
const ICONE = { ok: '✓', attention: '!', transfert: '↗' }
const COULEUR = { ok: 'bg-green-600', attention: 'bg-amber-500', transfert: 'bg-sky-600' }
type Reco = { lang: string; onresult: (e: { results: { 0: { 0: { transcript: string } } } }) => void; onend: () => void; onerror: () => void; start: () => void; stop: () => void }
const Reconnaissance = (window as unknown as { SpeechRecognition?: new () => Reco; webkitSpeechRecognition?: new () => Reco }).SpeechRecognition
  ?? (window as unknown as { webkitSpeechRecognition?: new () => Reco }).webkitSpeechRecognition
const synth = window.speechSynthesis

export default function Allo() {
  const [numeros, setNumeros] = useState<Numero[] | null>(null)
  const [erreur, setErreur] = useState<string | null>(null)
  const [choix, setChoix] = useState<Numero | null>(null)
  const [message, setMessage] = useState('')
  const [enCours, setEnCours] = useState(false)
  const [res, setRes] = useState<Resultat | null>(null)
  const [visibles, setVisibles] = useState(0)
  const [ecoute, setEcoute] = useState(false)
  const reco = useRef<Reco | null>(null)
  useEffect(() => { apiGet<Numero[]>('/appel/numeros').then((n) => { setNumeros(n); setChoix(n[0]); setMessage(n[0].exemple) }).catch((e: Error) => setErreur(e.message)); return () => synth?.cancel() }, [])

  const choisir = (n: Numero) => { setChoix(n); setMessage(n.exemple); setRes(null); setVisibles(0); synth?.cancel() }
  const lire = (t: string) => { if (!synth) return; synth.cancel(); const u = new SpeechSynthesisUtterance(t); u.lang = voix(); synth.speak(u) }
  const dicter = () => {
    if (!Reconnaissance) return
    if (ecoute) { reco.current?.stop(); return }
    const r = new Reconnaissance(); r.lang = voix()
    r.onresult = (e) => setMessage(e.results[0][0].transcript)
    r.onend = () => setEcoute(false); r.onerror = () => setEcoute(false)
    reco.current = r; setEcoute(true); r.start()
  }
  const appeler = async () => {
    if (!choix) return
    setEnCours(true); setErreur(null); setRes(null); setVisibles(0); synth?.cancel()
    try {
      const r = await apiPost<Resultat>('/appel', { numero: choix.numero, message })
      setRes(r)
      for (let i = 1; i <= r.etapes.length; i++) { await new Promise((ok) => setTimeout(ok, 650)); setVisibles(i) }
      lire(r.reponse)
    } catch (e) { setErreur((e as Error).message) } finally { setEnCours(false) }
  }

  if (!numeros) return erreur ? <p className="text-red-700">{t('Impossible de charger les numéros de démonstration', 'Unable to load the demo numbers')} : {erreur}</p> : <p className="text-slate-500">{t("Chargement… (le premier appel peut prendre jusqu'à 1 minute)", 'Loading… (the first call can take up to 1 minute)')}</p>
  return (
    <div className="space-y-4">
      <p className="text-slate-700">{t("Simulez un appel client : choisissez un numéro de la base, écrivez ou dictez son message, et regardez Okyla traiter l'appel.", 'Simulate a customer call: pick a number from the database, type or dictate the message, and watch Okyla handle the call.')}</p>
      <div className="grid gap-2 md:grid-cols-3" role="radiogroup" aria-label={t("Numéro appelant", "Calling number")}>
        {numeros.map((n) => (
          <button key={n.role} role="radio" aria-checked={choix?.role === n.role} onClick={() => choisir(n)}
            className={`rounded-2xl border-2 p-3 text-left ${choix?.role === n.role ? 'border-slate-900 bg-white' : 'border-slate-200 bg-white/60'}`}>
            <span className="block text-sm text-slate-500">{n.libelle}</span><span className="block text-lg font-semibold">{n.numero}</span>
          </button>
        ))}
      </div>
      <label className="block font-medium">{t('Message du client', 'Customer message')}
        <textarea value={message} onChange={(e) => setMessage(e.target.value)} rows={3} className="mt-1 block w-full rounded-2xl border border-slate-300 bg-white p-3 text-lg" />
      </label>
      <div className="flex gap-2">
        {Reconnaissance
          ? <button onClick={dicter} className={`min-h-14 rounded-2xl border-2 border-slate-900 px-5 text-lg ${ecoute ? 'bg-red-600 border-red-600 text-white' : 'bg-white'}`}>{ecoute ? t('⏹ Arrêter', '⏹ Stop') : t('🎤 Dicter', '🎤 Dictate')}</button>
          : <p className="self-center text-sm text-slate-500">{t("La dictée n'est pas disponible sur ce navigateur : écrivez le message.", 'Dictation is not available in this browser: type the message.')}</p>}
        <button onClick={appeler} disabled={enCours || message.trim().length < 2} className="min-h-14 flex-1 rounded-2xl bg-slate-900 text-lg font-medium text-white disabled:opacity-50">{enCours ? t('Appel en cours…', 'Call in progress…') : t('📞 Lancer l\u2019appel', '📞 Start the call')}</button>
      </div>
      {erreur && <p className="text-red-700">{t("L'appel a échoué", 'The call failed')} : {erreur}</p>}
      {res && (
        <ol className="space-y-2" aria-live="polite">
          {res.etapes.map((e, i) => (
            <li key={e.id} className={`flex gap-3 rounded-2xl border p-3 transition-all duration-500 ${i < visibles ? 'border-slate-200 bg-white opacity-100' : 'border-dashed border-slate-200 opacity-30'}`}>
              <span className={`mt-0.5 grid size-7 shrink-0 place-items-center rounded-full text-sm font-bold text-white ${i < visibles ? COULEUR[e.etat] : 'bg-slate-300'}`}>{i < visibles ? ICONE[e.etat] : i + 1}</span>
              <div className="min-w-0">
                <p className="font-semibold">{e.titre}{i < visibles && e.mode && <span className="ml-2 rounded-full bg-slate-100 px-2 py-0.5 text-xs font-normal text-slate-700">{e.mode}</span>}</p>
                {i < visibles && <p className="break-words text-sm text-slate-700">{e.detail}</p>}
              </div>
            </li>
          ))}
        </ol>
      )}
      {res && visibles >= res.etapes.length && (
        <div className="space-y-2 rounded-2xl bg-slate-900 p-4 text-white">
          <p className="text-sm text-slate-300">{t('Okyla répond :', 'Okyla replies:')}</p>
          <p className="text-lg">{res.reponse}</p>
          <div className="flex flex-wrap gap-2">
            <button onClick={() => lire(res.reponse)} className="min-h-12 rounded-full bg-white px-4 text-slate-900">{t('🔊 Réécouter', '🔊 Listen again')}</button>
            {res.demande && <a href="#/planificatrice" className="inline-flex min-h-12 items-center rounded-full border border-white px-4">{t('Voir la demande dans le Planning', 'See the request in the Planning')}</a>}
          </div>
        </div>
      )}
    </div>
  )
}
