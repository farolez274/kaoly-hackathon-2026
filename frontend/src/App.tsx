import Planning from './Planning'

export default function App() {
  return (
    <main className="min-h-screen bg-slate-50 text-slate-900">
      <div className="mx-auto max-w-4xl p-4 md:p-6 space-y-4">
        <header>
          <h1 className="text-2xl font-semibold">Brévane 2.0 · Pièce Trouvée</h1>
          <p className="text-slate-600">Planning des interventions : où est la pièce, qui peut partir maintenant.</p>
        </header>
        <Planning />
      </div>
    </main>
  )
}
