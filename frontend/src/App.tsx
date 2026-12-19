import { useEffect, useState } from 'react'
import Allo from './Allo'
import Kevin from './Kevin'
import Planning from './Planning'

const page = () => (location.hash === '#/planificatrice' ? 'planning' : location.hash === '#/technicien' ? 'technicien' : location.hash === '#/allo' ? 'allo' : 'accueil')

export default function App() {
  const [p, setP] = useState(page())
  useEffect(() => { const f = () => setP(page()); window.addEventListener('hashchange', f); return () => window.removeEventListener('hashchange', f) }, [])
  return (
    <main className="min-h-screen bg-slate-50 text-slate-900">
      <div className={`mx-auto p-4 md:p-6 space-y-4 ${p === 'planning' ? 'max-w-4xl' : p === 'allo' ? 'max-w-2xl' : 'max-w-xl'}`}>
        <header className="flex items-center justify-between gap-2">
          <h1 className="text-2xl font-semibold">Okyla</h1>
          {p !== 'accueil' && <a href="#/" className="rounded-full border border-slate-300 bg-white px-4 py-2 text-sm">Accueil</a>}
        </header>
        {p === 'accueil' && (
          <section className="space-y-4">
            <p className="text-xl font-medium">Okyla — le bon technicien, avec la bonne pièce, du premier coup.</p>
            <p className="text-lg text-slate-700">Un frigo en panne qui attend sa pièce, c'est un client qui attend : Okyla dit où est la pièce et qui peut partir maintenant.</p>
            <a href="#/planificatrice" className="block rounded-3xl bg-slate-900 text-white p-6 text-center text-2xl font-semibold">Planificatrice<span className="block mt-1 text-base font-normal text-slate-300">Voir le planning et débloquer les jobs</span></a>
            <a href="#/technicien" className="block rounded-3xl bg-white border-2 border-slate-900 p-6 text-center text-2xl font-semibold">Technicien<span className="block mt-1 text-base font-normal text-slate-600">Mes jobs du jour et le brief audio</span></a>
            <a href="#/allo" className="block rounded-3xl bg-white border-2 border-slate-900 p-6 text-center text-2xl font-semibold">Allô Okyla<span className="block mt-1 text-base font-normal text-slate-600">Simuler l'appel d'un client</span></a>
          </section>
        )}
        {p === 'planning' && <Planning />}
        {p === 'technicien' && <Kevin />}
        {p === 'allo' && <Allo />}
        <footer className="pt-6 text-center text-xs text-slate-400">Okyla · conçu pour Brévane Froid &amp; Cuisine</footer>
      </div>
    </main>
  )
}
