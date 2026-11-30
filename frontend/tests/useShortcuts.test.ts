import { describe, expect, test, vi } from 'vitest'
import { effectScope } from 'vue'
import { mount } from '@vue/test-utils'
import { useShortcuts } from '../src/composables/useShortcuts'
import { shortcutList } from '../src/shortcuts'
import ShortcutHelp from '../src/components/ShortcutHelp.vue'

describe('useShortcuts and ShortcutHelp', () => {
  test('dispatches registered handlers, prevents default, and cleans up on dispose', () => {
    const onSearch = vi.fn()
    const scope = effectScope()
    scope.run(() => useShortcuts({ 'focus-search': onSearch }, false))

    const ev = new KeyboardEvent('keydown', { key: 'k', ctrlKey: true, cancelable: true })
    document.dispatchEvent(ev)
    expect(onSearch).toHaveBeenCalledOnce()
    expect(ev.defaultPrevented).toBe(true)

    const unregistered = new KeyboardEvent('keydown', { key: '/', ctrlKey: true, cancelable: true })
    document.dispatchEvent(unregistered)
    expect(unregistered.defaultPrevented).toBe(false)

    scope.stop()
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'k', ctrlKey: true }))
    expect(onSearch).toHaveBeenCalledOnce()
  })

  test('ShortcutHelp renders all shortcut items', () => {
    const items = shortcutList(false)
    const wrapper = mount(ShortcutHelp, { props: { items } })
    for (const item of items) {
      expect(wrapper.text()).toContain(item.label)
    }
    wrapper.unmount()
  })
})
