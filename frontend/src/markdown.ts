import { ref } from 'vue'
import { Marked } from 'marked'
import DOMPurify from 'dompurify'
import { enableMath } from './math'
import 'katex/dist/katex.min.css'

type CodeHighlighter = (code: string, lang: string | undefined) => { html: string; language: string }

let activeHighlighter: CodeHighlighter | null = null
let loaderPromise: Promise<void> | null = null
export const highlighterReady = ref(false)

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

export function loadHighlighter(): Promise<void> {
  if (activeHighlighter) return Promise.resolve()
  if (!loaderPromise) {
    loaderPromise = import('./highlight')
      .then((mod) => {
        activeHighlighter = mod.highlightCode
        highlighterReady.value = true
      })
      .catch((error) => {
        console.warn('Failed to load syntax highlighter:', error)
        loaderPromise = null
      })
  }
  return loaderPromise
}

function renderCodeBlock(text: string, lang: string | undefined, enableHighlight: boolean): string {
  const result = enableHighlight && activeHighlighter
    ? activeHighlighter(text, lang)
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
}

function createParser(enableHighlight: boolean): Marked {
  const parser = new Marked({ breaks: true, gfm: true })
  enableMath(parser)
  parser.use({
    renderer: {
      code({ text, lang }) {
        return renderCodeBlock(text, lang, enableHighlight)
      },
    },
  })
  return parser
}

const highlightedMarkdown = createParser(true)
const plainMarkdown = createParser(false)
const FORBID_TAGS = ['img', 'iframe', 'style', 'video', 'audio', 'form', 'input']

// LRU cache for completed messages only; streaming frames bypass the cache to avoid evicting history.
const cache = new Map<string, string>()

export function renderMarkdown(content: string, options?: { highlight?: boolean }): string {
  const highlight = options?.highlight ?? true
  if (!highlight) {
    return DOMPurify.sanitize(plainMarkdown.parse(content, { async: false }), { FORBID_TAGS })
  }
  const hasCodeFence = content.includes('```') || content.includes('~~~')
  if (hasCodeFence && !activeHighlighter) {
    void loadHighlighter()
    return DOMPurify.sanitize(plainMarkdown.parse(content, { async: false }), { FORBID_TAGS })
  }
  const existing = cache.get(content)
  if (existing !== undefined) {
    cache.delete(content)
    cache.set(content, existing)
    return existing
  }
  const html = DOMPurify.sanitize(highlightedMarkdown.parse(content, { async: false }), { FORBID_TAGS })
  if (cache.size >= 24) cache.delete(cache.keys().next().value!)
  cache.set(content, html)
  return html
}
