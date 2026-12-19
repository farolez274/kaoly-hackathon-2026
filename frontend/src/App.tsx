import { useEffect, useState } from 'react'
import { apiGet } from './lib.api'

type Bonjour = { message: string; clients_lyon: number; bons_lyon: number; interventions_paris: number }

const fmt = (n: number) => n.toLocaleString('fr-FR')

export default function App() {
  const [data, setData] = useState<Bonjour | null>(null)
  const [error, setError] = useState<string | null>(null)

  const load = () => {
    setError(null)
    setData(null)
    apiGet<Bonjour>('/api/bonjour').then(setData).catch((e: Error) => setError(e.message))
  }
  useEffect(load, [])

  return (
    <main className="min-h-screen bg-slate-50 text-slate-900 flex items-center justify-center p-6">
      <div className="max-w-md w-full rounded-2xl bg-white shadow p-8 space-y-4">
        <h1 className="text-2xl font-semibold">Bon Parlé</h1>
        {!data && !error && <p className="text-slate-500">Connexion au serveur… (premier appel : jusqu'à 1 minute)</p>}
        {error && (
          <div className="space-y-3">
            <p className="text-red-700">Impossible de joindre le serveur : {error}</p>
            <button onClick={load} className="rounded-lg bg-slate-900 text-white px-4 py-2">Réessayer</button>
          </div>
        )}
        {data && (
          <div className="space-y-2">
            <p className="text-xl">{data.message}</p>
            <ul className="text-slate-700">
              <li>{fmt(data.clients_lyon)} clients à Lyon (fichier EBP)</li>
              <li>{fmt(data.bons_lyon)} bons d'intervention à Lyon</li>
              <li>{fmt(data.interventions_paris)} interventions à Paris</li>
            </ul>
          </div>
        )}
      </div>
    </main>
  )
}
