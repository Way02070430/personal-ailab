export type ShortcutAction = 'focus-search' | 'new-chat' | 'toggle-help' | 'escape'

export interface ShortcutInfo {
  action: ShortcutAction
  keys: string[]
  label: string
}

export function isMacPlatform(nav: { platform?: string; userAgent?: string } = navigator): boolean {
  const source = `${nav.platform || ''} ${nav.userAgent || ''}`
  return /mac|iphone|ipad|ipod/i.test(source)
}

export function resolveShortcut(event: KeyboardEvent, isMac: boolean): ShortcutAction | null {
  if (event.isComposing) return null
  if (event.key === 'Escape') return 'escape'
  const mod = isMac ? event.metaKey && !event.ctrlKey : event.ctrlKey && !event.metaKey
  if (!mod || event.altKey) return null
  const key = event.key.toLowerCase()
  if (key === 'k' && !event.shiftKey) return 'focus-search'
  if (key === 'o' && event.shiftKey) return 'new-chat'
  if (event.key === '/' && !event.shiftKey) return 'toggle-help'
  return null
}

export function shortcutList(isMac: boolean): ShortcutInfo[] {
  const mod = isMac ? '⌘' : 'Ctrl'
  return [
    { action: 'focus-search', keys: [mod, 'K'], label: '搜索历史对话' },
    { action: 'new-chat', keys: [mod, 'Shift', 'O'], label: '新建对话' },
    { action: 'toggle-help', keys: [mod, '/'], label: '打开/关闭快捷键帮助' },
    { action: 'escape', keys: ['Esc'], label: '关闭当前弹窗或菜单' },
  ]
}
