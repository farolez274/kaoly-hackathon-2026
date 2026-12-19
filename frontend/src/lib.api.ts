// URL de l'API : variable d'environnement Vercel VITE_API_URL (jamais d'URL locale en dur).
export const API_URL = (import.meta.env.VITE_API_URL ?? '').replace(/\/$/, '')

export async function apiGet<T>(path: string): Promise<T> {
  if (!API_URL) throw new Error("L'adresse de l'API n'est pas configurée (VITE_API_URL).")
  const res = await fetch(`${API_URL}${path}`)
  if (!res.ok) throw new Error(`Le serveur a répondu ${res.status}.`)
  return res.json() as Promise<T>
}

export async function apiPost<T>(path: string, body: unknown = {}): Promise<T> {
  if (!API_URL) throw new Error("L'adresse de l'API n'est pas configurée (VITE_API_URL).")
  const res = await fetch(`${API_URL}${path}`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) })
  if (!res.ok) {
    const d = await res.json().catch(() => null)
    throw new Error(d?.detail ?? `Le serveur a répondu ${res.status}.`)
  }
  return res.json() as Promise<T>
}
