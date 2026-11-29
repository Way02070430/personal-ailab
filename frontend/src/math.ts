import type { Marked } from 'marked'
import katex from 'katex'

export function enableMath(markdown: Marked) {
  const delimiters = [
    { left: '$$', right: '$$', display: true },
    { left: '\\[', right: '\\]', display: true },
    { left: '\\(', right: '\\)', display: false },
    { left: '$', right: '$', display: false },
  ]

  markdown.use({ extensions: [{
    name: 'math',
    level: 'inline',
    start(source) { return source.search(/\$|\\[([]/) },
    tokenizer(source) {
      for (const delimiter of delimiters) {
        if (!source.startsWith(delimiter.left)) continue
        if (delimiter.left === '$' && (source[1] === '$' || /\s/.test(source[1] || ''))) continue
        let end = source.indexOf(delimiter.right, delimiter.left.length)
        while (end !== -1 && source[end - 1] === '\\') end = source.indexOf(delimiter.right, end + delimiter.right.length)
        if (end === -1) continue
        const text = source.slice(delimiter.left.length, end)
        if (!text.trim()) continue
        // Inline dollar math may span lines (e.g. aligned), but not paragraphs.
        if (!delimiter.display && text.includes('\n\n')) continue
        return { type: 'math', raw: source.slice(0, end + delimiter.right.length), text, display: delimiter.display }
      }
      return undefined
    },
    renderer(token) {
      return katex.renderToString(token.text, {
        displayMode: token.display, throwOnError: false, trust: false,
        strict: 'ignore', maxExpand: 1000, maxSize: 20, output: 'htmlAndMathml',
      })
    },
  }] })

}
