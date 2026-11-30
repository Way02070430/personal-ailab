import { expect, test } from 'vitest'
import { Marked } from 'marked'
import { enableMath } from '../src/math'

const markdown = new Marked({ breaks: true, gfm: true })
enableMath(markdown)
const render = (text: string) => markdown.parse(text, { async: false })

test('all four math delimiters preserve LaTeX before markdown escaping', () => {
  const html = render(String.raw`Inline $E=mc^2$ and \(\sigma^2=E[X^2]-E[X]^2\).

$$\frac{1}{\sqrt{2\pi}}e^{-x^2/2}$$

\[\begin{bmatrix}a&b\\c&d\end{bmatrix}\]`)
  expect((html.match(/class="katex"/g) || []).length).toBe(4)
  expect((html.match(/class="katex-display"/g) || []).length).toBe(2)
  expect(html).not.toMatch(/katex-error/)
})

test('code blocks and inline code remain literal', () => {
  const html = render('`$x^2$`\n\n```latex\n$$x^2$$\n```')
  expect(html).not.toMatch(/class="katex"/)
  expect(html).toMatch(/<code>\$x\^2\$/)
})

test('aligned formulas in existing single dollar responses render', () => {
  const html = render(String.raw`$\begin{aligned}
E(X+Y)&=E(X)+E(Y)\\
&=2
\end{aligned}$`)
  expect(html).toMatch(/class="katex"/)
  expect(html).not.toMatch(/katex-error/)
})

test('an unfinished stream can be rerendered when delimiter arrives', () => {
  expect(render('Answer $\\frac{1}{2}')).not.toMatch(/class="katex"/)
  expect(render('Answer $\\frac{1}{2}$')).toMatch(/class="katex"/)
  expect(render('**bold** and $x$')).toMatch(/<strong>bold<\/strong>/)
})

test('untrusted TeX cannot generate external links or image requests', () => {
  const html = render(String.raw`$\href{javascript:alert(1)}{click}$ $\includegraphics{https://example.com/x.png}$`)
  expect(html).not.toMatch(/href=|<img|<script/)
})
