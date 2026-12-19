import { useEffect, useState } from 'react'
import Allo from './Allo'
import { setLang, t, useLang } from './i18n'
import Kevin from './Kevin'
import Planning from './Planning'

const page = () => (location.hash === '#/planificatrice' ? 'planning' : location.hash === '#/technicien' ? 'technicien' : location.hash === '#/allo' ? 'allo' : 'accueil')

export default function App() {
  const lang = useLang()
  const [p, setP] = useState(page())
  useEffect(() => { const f = () => setP(page()); window.addEventListener('hashchange', f); return () => window.removeEventListener('hashchange', f) }, [])
  useEffect(() => { document.title = t('Okyla — le bon technicien, avec la bonne pièce, du premier coup', 'Okyla — the right technician, with the right part, first time') }, [lang])
  return (
    <main className="min-h-screen bg-slate-50 text-slate-900">
      <div className={`mx-auto p-4 md:p-6 space-y-4 ${p === 'planning' ? 'max-w-4xl' : p === 'allo' ? 'max-w-2xl' : 'max-w-xl'}`}>
        <header className="flex items-center justify-between gap-2">
          <a href="#/" className="flex items-center gap-2"><img src="/favicon.svg" alt="" className="size-9" /><h1 className="text-2xl font-semibold">Okyla</h1></a>
          <div className="flex items-center gap-2">
            <div role="group" aria-label={t('Langue', 'Language')} className="flex overflow-hidden rounded-full border border-slate-300 bg-white text-sm">
              {(['fr', 'en'] as const).map((l) => (
                <button key={l} onClick={() => setLang(l)} aria-pressed={lang === l} className={`px-3 py-2 ${lang === l ? 'bg-slate-900 text-white' : ''}`}>{l.toUpperCase()}</button>
              ))}
            </div>
            {p !== 'accueil' && <a href="#/" className="rounded-full border border-slate-300 bg-white px-4 py-2 text-sm">{t('Accueil', 'Home')}</a>}
          </div>
        </header>
        {p === 'accueil' && (
          <section className="space-y-4">
            <p className="text-xl font-medium">{t('Okyla — le bon technicien, avec la bonne pièce, du premier coup.', 'Okyla — the right technician, with the right part, first time.')}</p>
            <p className="text-lg text-slate-700">{t("Un frigo en panne qui attend sa pièce, c'est un client qui attend : Okyla dit où est la pièce et qui peut partir maintenant.", 'A broken fridge waiting for its part is a customer waiting: Okyla tells you where the part is and who can leave now.')}</p>
            <a href="#/planificatrice" className="block rounded-3xl bg-slate-900 text-white p-6 text-center text-2xl font-semibold">{t('Planificatrice', 'Planner')}<span className="block mt-1 text-base font-normal text-slate-300">{t('Voir le planning et débloquer les jobs', 'See the planning and release jobs')}</span></a>
            <a href="#/technicien" className="block rounded-3xl bg-white border-2 border-slate-900 p-6 text-center text-2xl font-semibold">{t('Technicien', 'Technician')}<span className="block mt-1 text-base font-normal text-slate-600">{t('Mes jobs du jour et le brief audio', 'My jobs of the day and the audio brief')}</span></a>
            <a href="#/allo" className="block rounded-3xl bg-white border-2 border-slate-900 p-6 text-center text-2xl font-semibold">{t('Allô Okyla', 'Hello Okyla')}<span className="block mt-1 text-base font-normal text-slate-600">{t("Simuler l'appel d'un client", 'Simulate a customer call')}</span></a>
          </section>
        )}
        {p === 'planning' && <Planning key={lang} />}
        {p === 'technicien' && <Kevin key={lang} />}
        {p === 'allo' && <Allo key={lang} />}
        <footer className="pt-6 text-center text-xs text-slate-400">{t('Okyla · conçu pour Brévane Froid & Cuisine', 'Okyla · built for Brévane Froid & Cuisine')}</footer>
      </div>
    </main>
  )
}
