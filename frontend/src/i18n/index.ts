import { createI18n } from 'vue-i18n'
import fr from './fr'
import en from './en'
import zh from './zh'

export type Lang = 'fr' | 'en' | 'zh'
/** order of the language switch: Chinese first, as the app is mainly used in Chinese */
export const LANGS: Lang[] = ['zh', 'en', 'fr']
export const LANG_LABEL: Record<Lang, string> = { zh: '中文', en: 'EN', fr: 'FR' }
export const LANG_NAME: Record<Lang, string> = { zh: '中文', en: 'English', fr: 'Français' }

function initialLang(): Lang {
  try {
    const saved = localStorage.getItem('nitobad.lang')
    if (saved === 'fr' || saved === 'en' || saved === 'zh') return saved
  } catch {
    /* storage unavailable */
  }
  const browser = (navigator.language || '').toLowerCase()
  if (browser.startsWith('zh')) return 'zh'
  if (browser.startsWith('fr')) return 'fr'
  return 'en'
}

export const i18n = createI18n({
  legacy: false,
  locale: initialLang(),
  fallbackLocale: 'en',
  messages: { zh, en, fr },
})

export function setLang(lang: Lang) {
  i18n.global.locale.value = lang
  document.documentElement.lang = lang === 'zh' ? 'zh-CN' : lang
  try {
    localStorage.setItem('nitobad.lang', lang)
  } catch {
    /* ignore */
  }
}
