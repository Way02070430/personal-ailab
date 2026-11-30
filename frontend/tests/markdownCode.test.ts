import DOMPurify from 'dompurify'
import { afterEach, beforeAll, describe, expect, test, vi } from 'vitest'
import { loadHighlighter, renderMarkdown } from '../src/markdown'

const FORBIDDEN_TAGS = new Set(['script', 'img', 'iframe', 'style', 'video', 'audio', 'form', 'input'])

function assertDomIsSafe(html: string) {
  const container = document.createElement('div')
  container.innerHTML = html
  for (const el of Array.from(container.querySelectorAll('*'))) {
    const tag = el.tagName.toLowerCase()
    expect(FORBIDDEN_TAGS.has(tag), `Forbidden tag <${tag}> survived sanitization`).toBe(false)
    for (const attr of Array.from(el.attributes)) {
      const name = attr.name.toLowerCase()
      expect(name.startsWith('on'), `Dangerous event attribute "${name}" survived on <${tag}>`).toBe(false)
      if (name === 'href' || name === 'src') {
        expect(attr.value.trim().toLowerCase().startsWith('javascript:'), `javascript: URL survived on <${tag}>`).toBe(false)
      }
    }
  }
}

beforeAll(async () => {
  await loadHighlighter()
})

afterEach(() => {
  vi.restoreAllMocks()
})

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

  test('streaming renders do not evict completed highlighted messages from cache', () => {
    const completed = '```ts\nexport const answer: number = 42\n```'
    const sanitizeSpy = vi.spyOn(DOMPurify, 'sanitize')

    const first = renderMarkdown(completed, { highlight: true })
    expect(first).toContain('hljs-number')
    const afterFirst = sanitizeSpy.mock.calls.length

    for (let i = 0; i < 30; i++) {
      renderMarkdown(`streaming chunk ${i}\n\n\`\`\`python\nx = ${i}\n\`\`\``, { highlight: false })
    }
    const afterStreaming = sanitizeSpy.mock.calls.length
    expect(afterStreaming).toBe(afterFirst + 30)

    const second = renderMarkdown(completed, { highlight: true })
    expect(second).toBe(first)
    expect(sanitizeSpy.mock.calls.length).toBe(afterStreaming)
  })

  test('strips dangerous tags, event attributes, and javascript URLs in real parsed DOM', () => {
    const payloads = [
      '```html\n<img src=x onerror=alert(1)>\n```\n\n<div onclick="alert(2)" onmouseover="alert(3)">safe</div><script>evil()</script>',
      '```python" onmouseover="alert(1)\nprint(1)\n```\n\n<a href="javascript:alert(4)" onload="evil()">link</a>',
      '<svg onload="alert(5)"><animate onbegin="alert(6)"></animate></svg><details open ontoggle="alert(7)">x</details>',
    ]
    for (const payload of payloads) {
      assertDomIsSafe(renderMarkdown(payload, { highlight: true }))
      assertDomIsSafe(renderMarkdown(payload, { highlight: false }))
    }
  })
})
