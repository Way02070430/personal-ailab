import { test } from 'node:test'
import assert from 'node:assert/strict'
import { Marked } from 'marked'
import { enableMath } from '../src/math.ts'

const markdown = new Marked({ breaks: true, gfm: true })
enableMath(markdown)
const render = (text: string) => markdown.parse(text, { async: false })

test('all four math delimiters preserve LaTeX before markdown escaping', () => {
  const html = render(String.raw`Inline $E=mc^2$ and \(\sigma^2=E[X^2]-E[X]^2\).

$$\frac{1}{\sqrt{2\pi}}e^{-x^2/2}$$

\[\begin{bmatrix}a&b\\c&d\end{bmatrix}\]`)
  assert.equal((html.match(/class="katex"/g) || []).length, 4)
  assert.equal((html.match(/class="katex-display"/g) || []).length, 2)
  assert.doesNotMatch(html, /katex-error/)
})

test('code blocks and inline code remain literal', () => {
  const html = render('`$x^2$`\n\n```latex\n$$x^2$$\n```')
  assert.doesNotMatch(html, /class="katex"/)
  assert.match(html, /<code>\$x\^2\$/)
})

test('aligned formulas in existing single dollar responses render', () => {
  const html = render(String.raw`$\begin{aligned}
E(X+Y)&=E(X)+E(Y)\\
&=2
\end{aligned}$`)
  assert.match(html, /class="katex"/)
  assert.doesNotMatch(html, /katex-error/)
})

test('an unfinished stream can be rerendered when delimiter arrives', () => {
  assert.doesNotMatch(render('Answer $\\frac{1}{2}'), /class="katex"/)
  assert.match(render('Answer $\\frac{1}{2}$'), /class="katex"/)
  assert.match(render('**bold** and $x$'), /<strong>bold<\/strong>/)
})

test('untrusted TeX cannot generate external links or image requests', () => {
  const html = render(String.raw`$\href{javascript:alert(1)}{click}$ $\includegraphics{https://example.com/x.png}$`)
  assert.doesNotMatch(html, /href=|<img|<script/)
})
