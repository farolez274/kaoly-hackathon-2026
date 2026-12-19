import { useSyncExternalStore } from 'react'

export type Lang = 'fr' | 'en'
let lang: Lang = localStorage.getItem('lang') === 'en' ? 'en' : 'fr' // français par défaut : le client est français
const abonnes = new Set<() => void>()

export const getLang = () => lang
export const setLang = (l: Lang) => { lang = l; localStorage.setItem('lang', l); document.documentElement.lang = l; abonnes.forEach((f) => f()) }
export const useLang = () => useSyncExternalStore((f) => { abonnes.add(f); return () => { abonnes.delete(f) } }, () => lang)
export const t = (fr: string, en: string) => (lang === 'en' ? en : fr)
export const locale = () => (lang === 'en' ? 'en-US' : 'fr-FR')
export const voix = () => (lang === 'en' ? 'en-US' : 'fr-FR')
document.documentElement.lang = lang
