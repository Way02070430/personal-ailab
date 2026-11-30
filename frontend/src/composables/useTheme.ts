import { computed, onScopeDispose, ref } from 'vue'
import {
  applyTheme,
  readThemePreference,
  resolveTheme,
  writeThemePreference,
} from '../theme'
import type { ResolvedTheme, ThemePreference } from '../theme'

export function useTheme() {
  const preference = ref<ThemePreference>(readThemePreference(window.localStorage))
  const media = typeof window.matchMedia === 'function'
    ? window.matchMedia('(prefers-color-scheme: dark)')
    : null
  const systemDark = ref<boolean>(media?.matches ?? false)

  const resolved = computed<ResolvedTheme>(() => resolveTheme(preference.value, systemDark.value))

  function syncDom() {
    applyTheme(document.documentElement, resolved.value)
  }

  function setPreference(value: ThemePreference) {
    preference.value = value
    writeThemePreference(window.localStorage, value)
    syncDom()
  }

  const onSystemChange = (event: MediaQueryListEvent) => {
    systemDark.value = event.matches
    if (preference.value === 'system') syncDom()
  }

  syncDom()
  media?.addEventListener('change', onSystemChange)
  onScopeDispose(() => {
    media?.removeEventListener('change', onSystemChange)
  })

  return { preference, resolved, setPreference }
}
