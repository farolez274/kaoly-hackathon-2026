// URL de l'API : variable d'environnement Vercel VITE_API_URL (jamais d'URL locale en dur).
import { getLang, t } from './i18n'

export const API_URL = (import.meta.env.VITE_API_URL ?? '').replace(/\/$/, '')

export async function apiGet<T>(path: string): Promise<T> {
  if (!API_URL) throw new Error(t("L'adresse de l'API n'est pas configurée (VITE_API_URL).", "The API address is not configured (VITE_API_URL)."))
  const res = await fetch(`${API_URL}${path}`, { headers: { 'x-lang': getLang() } })
  if (!res.ok) throw new Error(t(`Le serveur a répondu ${res.status}.`, `The server answered ${res.status}.`))
  return res.json() as Promise<T>
}

export async function apiPost<T>(path: string, body: unknown = {}): Promise<T> {
  if (!API_URL) throw new Error(t("L'adresse de l'API n'est pas configurée (VITE_API_URL).", "The API address is not configured (VITE_API_URL)."))
  const res = await fetch(`${API_URL}${path}`, { method: 'POST', headers: { 'content-type': 'application/json', 'x-lang': getLang() }, body: JSON.stringify(body) })
  if (!res.ok) {
    const d = await res.json().catch(() => null)
    throw new Error(d?.detail ?? t(`Le serveur a répondu ${res.status}.`, `The server answered ${res.status}.`))
  }
  return res.json() as Promise<T>
}
