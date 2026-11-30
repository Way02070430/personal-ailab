import { describe, expect, test } from 'vitest'
import { resolveShortcut, shortcutList } from '../src/shortcuts'

function keyEvent(init: KeyboardEventInit): KeyboardEvent {
  return new KeyboardEvent('keydown', init)
}

describe('shortcuts resolver', () => {
  test('resolves Windows/Linux and Mac shortcuts accurately', () => {
    expect(resolveShortcut(keyEvent({ key: 'k', ctrlKey: true }), false)).toBe('focus-search')
    expect(resolveShortcut(keyEvent({ key: 'k', metaKey: true }), true)).toBe('focus-search')
    expect(resolveShortcut(keyEvent({ key: 'k', ctrlKey: true }), true)).toBeNull()
    expect(resolveShortcut(keyEvent({ key: 'O', ctrlKey: true, shiftKey: true }), false)).toBe('new-chat')
    expect(resolveShortcut(keyEvent({ key: 'O', metaKey: true, shiftKey: true }), true)).toBe('new-chat')
    expect(resolveShortcut(keyEvent({ key: '/', ctrlKey: true }), false)).toBe('toggle-help')
    expect(resolveShortcut(keyEvent({ key: 'Escape' }), false)).toBe('escape')
  })

  test('ignores shortcuts during IME composition and formats platform key labels', () => {
    const composing = keyEvent({ key: 'k', ctrlKey: true, isComposing: true })
    expect(resolveShortcut(composing, false)).toBeNull()
    expect(shortcutList(true)[0].keys).toEqual(['⌘', 'K'])
    expect(shortcutList(false)[0].keys).toEqual(['Ctrl', 'K'])
  })
})
