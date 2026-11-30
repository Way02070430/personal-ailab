import { describe, expect, test } from 'vitest'
import { renderMarkdown } from '../src/markdown'

describe('markdown code blocks', () => {
  test('renders code block header, language label, copy button, and syntax tokens', () => {
    const md = '```python\ndef hello():\n    return "ok"\n```'
    const highlighted = renderMarkdown(md, { highlight: true })
    expect(highlighted).toContain('class="code-block"')
    expect(highlighted).toContain('<span class="code-lang">python</span>')
    expect(highlighted).toContain('data-code-copy')
    expect(highlighted).toContain('hljs-keyword')

    const streaming = renderMarkdown(md, { highlight: false })
    expect(streaming).toContain('<span class="code-lang">python</span>')
    expect(streaming).not.toContain('hljs-keyword')
  })

  test('keeps XSS protections intact inside and around code blocks', () => {
    const md = '```html\n<img src=x onerror=alert(1)>\n```\n\n<div onclick="alert(2)">safe</div><script>evil()</script>'
    const html = renderMarkdown(md)
    expect(html).not.toMatch(/<script|onclick=|onerror=|<img/i)
    expect(html).toContain('safe')
  })
})
