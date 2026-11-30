import { Marked } from 'marked'
import DOMPurify from 'dompurify'
import { enableMath } from './math'
import { escapeHtml, highlightCode } from './highlight'
import 'katex/dist/katex.min.css'

function createParser(enableHighlight: boolean): Marked {
  const parser = new Marked({ breaks: true, gfm: true })
  enableMath(parser)
  parser.use({
    renderer: {
      code({ text, lang }) {
        const result = enableHighlight
          ? highlightCode(text, lang)
          : { html: escapeHtml(text), language: (lang || '').trim().toLowerCase().split(/\s+/)[0] || 'text' }
        const safeLang = escapeHtml(result.language)
        return (
          `<div class="code-block">` +
          `<div class="code-header">` +
          `<span class="code-lang">${safeLang}</span>` +
          `<button type="button" class="code-copy" data-code-copy aria-label="复制代码">复制</button>` +
          `</div>` +
          `<pre><code class="hljs language-${safeLang}">${result.html}</code></pre>` +
          `</div>`
        )
      },
    },
  })
  return parser
}

const highlightedMarkdown = createParser(true)
const plainMarkdown = createParser(false)

// Cache completed and unchanged responses: a long stream must not reparse its history per token.
const cache = new Map<string, string>()

export function renderMarkdown(content: string, options?: { highlight?: boolean }): string {
  const highlight = options?.highlight ?? true
  const cacheKey = `${highlight ? '1' : '0'}:${content}`
  const existing = cache.get(cacheKey)
  if (existing !== undefined) return existing
  const parser = highlight ? highlightedMarkdown : plainMarkdown
  const html = DOMPurify.sanitize(parser.parse(content, { async: false }), {
    FORBID_TAGS: ['img', 'iframe', 'style', 'video', 'audio', 'form', 'input'],
  })
  if (cache.size >= 24) cache.delete(cache.keys().next().value!)
  cache.set(cacheKey, html)
  return html
}
