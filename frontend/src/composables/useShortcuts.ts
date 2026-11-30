import { onScopeDispose } from 'vue'
import { isMacPlatform, resolveShortcut } from '../shortcuts'
import type { ShortcutAction } from '../shortcuts'

export function useShortcuts(
  handlers: Partial<Record<ShortcutAction, () => void>>,
  isMac = isMacPlatform(),
): void {
  const onKeydown = (event: KeyboardEvent) => {
    const action = resolveShortcut(event, isMac)
    if (!action) return
    const handler = handlers[action]
    if (!handler) return
    if (action !== 'escape') event.preventDefault()
    handler()
  }

  document.addEventListener('keydown', onKeydown)
  onScopeDispose(() => {
    document.removeEventListener('keydown', onKeydown)
  })
}
