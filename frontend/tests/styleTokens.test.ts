import fs from 'node:fs'
import path from 'node:path'
import { describe, expect, test } from 'vitest'

const SRC_DIR = path.resolve(__dirname, '../src')
const STYLES_DIR = path.join(SRC_DIR, 'styles')
const REQUIRED_TOKENS = [
  '--color-bg',
  '--color-surface',
  '--color-surface-raised',
  '--color-surface-sunken',
  '--color-border',
  '--color-text',
  '--color-text-muted',
  '--color-accent',
  '--color-accent-hover',
  '--color-accent-soft',
  '--color-danger',
  '--code-bg',
  '--code-header-bg',
  '--code-text',
  '--hl-keyword',
  '--hl-string',
  '--hl-comment',
]

describe('design tokens and CSS hygiene (AC-4, AC-9)', () => {
  test('tokens.css defines core palette in light, dark, and system-dark fallback blocks', () => {
    const css = fs.readFileSync(path.join(STYLES_DIR, 'tokens.css'), 'utf-8')
    const lightBlock = css.slice(0, css.indexOf(":root[data-theme='dark']"))
    const darkBlock = css.slice(css.indexOf(":root[data-theme='dark']"), css.indexOf('@media (prefers-color-scheme: dark)'))
    const mediaBlock = css.slice(css.indexOf('@media (prefers-color-scheme: dark)'))

    for (const token of REQUIRED_TOKENS) {
      expect(lightBlock).toContain(token)
      expect(darkBlock).toContain(token)
      expect(mediaBlock).toContain(token)
    }
  })

  test('no hardcoded hex colors exist in styles/*.css (outside tokens.css) or auth.css', () => {
    const hexPattern = /#[0-9a-fA-F]{3,8}\b/
    const styleFiles = fs
      .readdirSync(STYLES_DIR)
      .filter((name) => name.endsWith('.css') && name !== 'tokens.css')
      .map((name) => path.join(STYLES_DIR, name))
    const targets = [...styleFiles, path.join(SRC_DIR, 'auth.css')]

    for (const file of targets) {
      const content = fs.readFileSync(file, 'utf-8')
      expect(content, `${path.basename(file)} contains hardcoded hex color`).not.toMatch(hexPattern)
      const maxLine = Math.max(...content.split('\n').map((line) => line.length))
      expect(maxLine, `${path.basename(file)} has compressed line > 200 chars`).toBeLessThanOrEqual(200)
    }
  })

  test('style.css is an imports-only entry and legacy aliases are retired', () => {
    const styleEntry = fs.readFileSync(path.join(SRC_DIR, 'style.css'), 'utf-8')
    const nonEmptyLines = styleEntry.split('\n').map((line) => line.trim()).filter(Boolean)
    expect(nonEmptyLines.length).toBeGreaterThan(0)
    for (const line of nonEmptyLines) {
      expect(line).toMatch(/^@import '\.\/styles\/[a-z]+\.css';$/)
    }
    const tokens = fs.readFileSync(path.join(STYLES_DIR, 'tokens.css'), 'utf-8')
    expect(tokens).not.toMatch(/--accent:|--text:|--muted:|--line:/)
  })

  test('layout.css constrains grid height so chat-scroll scrolls and composer stays pinned', () => {
    const layout = fs.readFileSync(path.join(STYLES_DIR, 'layout.css'), 'utf-8')
    const workspaceBlock = layout.match(/\.workspace\s*\{[^}]*\}/)?.[0] || ''
    const mainPanelBlock = layout.match(/\.main-panel\s*\{[^}]*\}/)?.[0] || ''
    expect(workspaceBlock).toContain('grid-template-rows: minmax(0, 1fr)')
    expect(mainPanelBlock).toContain('min-height: 0')
    expect(mainPanelBlock).toContain('overflow: hidden')
  })
})
