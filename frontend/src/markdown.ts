import { Marked } from 'marked'
import DOMPurify from 'dompurify'
import { enableMath } from './math'
import 'katex/dist/katex.min.css'

const markdown = new Marked({ breaks: true, gfm: true })
enableMath(markdown)

// Cache completed and unchanged responses: a long stream must not reparse its history per token.
const cache = new Map<string, string>()
export function renderMarkdown(content: string): string {
  const existing = cache.get(content)
  if (existing !== undefined) return existing
  const html = DOMPurify.sanitize(markdown.parse(content, { async: false }), {
    FORBID_TAGS: ['img', 'iframe', 'style', 'video', 'audio', 'form', 'input'],
  })
  if (cache.size >= 24) cache.delete(cache.keys().next().value!)
  cache.set(content, html)
  return html
}
