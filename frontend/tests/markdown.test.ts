import { describe, expect, test } from 'vitest'
import { renderMarkdown } from '../src/markdown'

describe('renderMarkdown', () => {
  test('renders GFM markdown and KaTeX math together', () => {
    const html = renderMarkdown('### Title\n\n**Bold** and $a^2 + b^2 = c^2$\n\n| A | B |\n| - | - |\n| 1 | 2 |')
    expect(html).toContain('<h3>Title</h3>')
    expect(html).toContain('<strong>Bold</strong>')
    expect(html).toContain('class="katex"')
    expect(html).toContain('<table>')
  })

  test('strips forbidden tags and XSS vectors via DOMPurify', () => {
    const payload = [
      '<script>alert(1)</script>',
      '<img src="https://evil.test/x.png" onerror="alert(2)">',
      '<iframe src="https://evil.test"></iframe>',
      '<style>body{display:none}</style>',
      '<form><input type="text"></form>',
      '<a href="javascript:alert(3)" onclick="alert(4)">bad</a>',
    ].join('\n')
    const html = renderMarkdown(payload)
    expect(html).not.toMatch(/<script|<img|<iframe|<style|<form|<input|onerror|onclick|javascript:/i)
  })

  test('returns consistent output across cache hits and >24 entry evictions', () => {
    const first = renderMarkdown('cache-entry-0')
    expect(renderMarkdown('cache-entry-0')).toBe(first)
    for (let i = 1; i <= 30; i++) {
      expect(renderMarkdown(`cache-entry-${i}`)).toContain(`cache-entry-${i}`)
    }
    expect(renderMarkdown('cache-entry-0')).toBe(first)
  })
})
