import { describe, expect, test } from 'vitest'
import { highlightCode } from '../src/highlight'

describe('highlightCode', () => {
  test('highlights registered languages and common aliases', () => {
    const py = highlightCode('def add(a, b):\n    return a + b', 'py')
    expect(py.language).toBe('py')
    expect(py.html).toContain('hljs-keyword')

    const ts = highlightCode('const count: number = 42', 'ts')
    expect(ts.html).toContain('hljs-number')

    const sh = highlightCode('echo "hello"', 'sh')
    expect(sh.html).toContain('hljs-string')
  })

  test('escapes HTML safely for unknown or empty languages without auto-detection', () => {
    const unknown = highlightCode('<script>alert(1)</script>', 'brainfuck')
    expect(unknown.language).toBe('text')
    expect(unknown.html).toBe('&lt;script&gt;alert(1)&lt;/script&gt;')
    expect(unknown.html).not.toContain('hljs-')

    const missing = highlightCode('plain <b>text</b>', undefined)
    expect(missing.language).toBe('text')
    expect(missing.html).toContain('&lt;b&gt;')
  })
})
