import fs from 'node:fs'
import path from 'node:path'
import { describe, expect, test } from 'vitest'

const ROOT = path.resolve(__dirname, '..')
const SRC_DIR = path.join(ROOT, 'src')

function collectSourceFiles(dir: string): string[] {
  const results: string[] = []
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name)
    if (entry.isDirectory()) results.push(...collectSourceFiles(full))
    else if (/\.(ts|vue|css)$/.test(entry.name)) results.push(full)
  }
  return results
}

describe('AI Lab rebrand static scan (AC-8)', () => {
  test('removes legacy QwenLab / Qwen Lab brand strings while keeping Qwen3.5-9B model name', () => {
    const files = [path.join(ROOT, 'index.html'), ...collectSourceFiles(SRC_DIR)]
    const legacyPattern = /QwenLab|Qwen Lab|Qwen<span[^>]*>Lab/
    let foundModelName = false

    for (const file of files) {
      const text = fs.readFileSync(file, 'utf-8')
      expect(text, `Legacy brand string in ${path.relative(ROOT, file)}`).not.toMatch(legacyPattern)
      if (text.includes('Qwen3.5-9B')) foundModelName = true
    }
    expect(foundModelName).toBe(true)
  })
})
