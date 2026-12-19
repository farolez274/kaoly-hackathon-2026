import { useEffect, useState } from 'react'
import { apiGet } from './lib.api'

export default function App() {
  const [etat, setEtat] = useState<'attente' | 'ok' | 'erreur'>('attente')
  const verifier = () => {
    setEtat('attente')
    apiGet<{ status: string }>('/health').then(() => setEtat('ok')).catch(() => setEtat('erreur'))
  }
  useEffect(verifier, [])

  return (
    <main className="min-h-screen bg-slate-50 text-slate-900 flex items-center justify-center p-6">
      <div className="max-w-md w-full rounded-2xl bg-white shadow p-8 space-y-3">
        <h1 className="text-2xl font-semibold">Brévane 2.0</h1>
        <p className="text-slate-600">Retrouver la bonne pièce, au bon endroit, pour remettre les frigos en marche plus vite.</p>
        {etat === 'attente' && <p className="text-slate-500 text-sm">Connexion au serveur… (le premier appel peut prendre jusqu'à 1 minute)</p>}
        {etat === 'ok' && <p className="text-green-700 text-sm">Serveur en ligne. Les écrans arrivent.</p>}
        {etat === 'erreur' && (
          <div className="space-y-2">
            <p className="text-red-700 text-sm">Impossible de joindre le serveur.</p>
            <button onClick={verifier} className="rounded-lg bg-slate-900 text-white px-4 py-2">Réessayer</button>
          </div>
        )}
      </div>
    </main>
  )
}
