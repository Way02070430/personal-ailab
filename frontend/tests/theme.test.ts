import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest'
import { effectScope } from 'vue'
import {
  THEME_STORAGE_KEY,
  applyTheme,
  initTheme,
  readThemePreference,
  resolveTheme,
  writeThemePreference,
} from '../src/theme'
import { useTheme } from '../src/composables/useTheme'

function installMatchMedia(initialDark: boolean) {
  let listener: ((event: MediaQueryListEvent) => void) | null = null
  const removeEventListener = vi.fn(() => { listener = null })
  const mql = {
    matches: initialDark,
    media: '(prefers-color-scheme: dark)',
    addEventListener: vi.fn((_ev: string, fn: (event: MediaQueryListEvent) => void) => { listener = fn }),
    removeEventListener,
  }
  Object.defineProperty(window, 'matchMedia', { writable: true, configurable: true, value: vi.fn(() => mql) })
  return {
    trigger(dark: boolean) {
      mql.matches = dark
      listener?.({ matches: dark } as MediaQueryListEvent)
    },
    removeEventListener,
  }
}

beforeEach(() => {
  localStorage.clear()
  document.documentElement.removeAttribute('data-theme')
  document.documentElement.style.colorScheme = ''
})

afterEach(() => {
  vi.restoreAllMocks()
})

describe('theme helpers', () => {
  test('reads preference with fallback to system for missing or invalid values', () => {
    expect(readThemePreference(localStorage)).toBe('system')
    localStorage.setItem(THEME_STORAGE_KEY, 'neon')
    expect(readThemePreference(localStorage)).toBe('system')
    writeThemePreference(localStorage, 'dark')
    expect(readThemePreference(localStorage)).toBe('dark')
  })

  test('resolves all preference combinations and applies DOM attributes', () => {
    expect(resolveTheme('light', true)).toBe('light')
    expect(resolveTheme('dark', false)).toBe('dark')
    expect(resolveTheme('system', false)).toBe('light')
    expect(resolveTheme('system', true)).toBe('dark')

    applyTheme(document.documentElement, 'dark')
    expect(document.documentElement.getAttribute('data-theme')).toBe('dark')
    expect(document.documentElement.style.colorScheme).toBe('dark')
  })

  test('initTheme initializes DOM before mount', () => {
    installMatchMedia(true)
    expect(initTheme(window)).toBe('dark')
    expect(document.documentElement.getAttribute('data-theme')).toBe('dark')
  })
})

describe('useTheme composable', () => {
  test('switches themes, reacts to system changes, and cleans up listener', () => {
    const media = installMatchMedia(false)
    const scope = effectScope()
    const state = scope.run(() => useTheme())!

    expect(state.resolved.value).toBe('light')
    media.trigger(true)
    expect(state.resolved.value).toBe('dark')
    expect(document.documentElement.getAttribute('data-theme')).toBe('dark')

    state.setPreference('light')
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe('light')
    expect(document.documentElement.getAttribute('data-theme')).toBe('light')

    scope.stop()
    expect(media.removeEventListener).toHaveBeenCalledOnce()
  })
})
