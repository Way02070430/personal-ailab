export type ThemePreference = 'light' | 'dark' | 'system'
export type ResolvedTheme = 'light' | 'dark'

export const THEME_STORAGE_KEY = 'ai-lab-theme'
const VALID_PREFERENCES = new Set<ThemePreference>(['light', 'dark', 'system'])
const THEME_COLORS: Record<ResolvedTheme, string> = {
  light: '#f6f9f9',
  dark: '#0f1615',
}

export function readThemePreference(storage: Storage): ThemePreference {
  const raw = storage.getItem(THEME_STORAGE_KEY)
  return raw && VALID_PREFERENCES.has(raw as ThemePreference) ? (raw as ThemePreference) : 'system'
}

export function writeThemePreference(storage: Storage, value: ThemePreference): void {
  storage.setItem(THEME_STORAGE_KEY, value)
}

export function resolveTheme(preference: ThemePreference, systemDark: boolean): ResolvedTheme {
  if (preference === 'system') return systemDark ? 'dark' : 'light'
  return preference
}

function syncThemeColorMeta(doc: Document | null, resolved: ResolvedTheme): void {
  if (!doc?.head) return
  const metas = Array.from(doc.head.querySelectorAll<HTMLMetaElement>('meta[name="theme-color"]'))
  const target = metas[0] || doc.createElement('meta')
  target.name = 'theme-color'
  target.removeAttribute('media')
  target.content = THEME_COLORS[resolved]
  if (!target.parentNode) doc.head.appendChild(target)
  for (const extra of metas.slice(1)) extra.remove()
}

export function applyTheme(root: HTMLElement, resolved: ResolvedTheme): void {
  root.setAttribute('data-theme', resolved)
  root.style.colorScheme = resolved
  syncThemeColorMeta(root.ownerDocument, resolved)
}

export function initTheme(win: Window): ResolvedTheme {
  const preference = readThemePreference(win.localStorage)
  const systemDark = typeof win.matchMedia === 'function'
    ? win.matchMedia('(prefers-color-scheme: dark)').matches
    : false
  const resolved = resolveTheme(preference, systemDark)
  applyTheme(win.document.documentElement, resolved)
  return resolved
}
