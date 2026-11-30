import { describe, expect, test } from 'vitest'
import {
  MAX_IMAGE_BYTES,
  firstImageFromTransfer,
  readImageFile,
  validateImageFile,
} from '../src/attachments'

describe('attachments helpers', () => {
  test('validates allowed image types and 6MB size cap', () => {
    expect(validateImageFile(new File(['ok'], 'a.png', { type: 'image/png' }))).toBeNull()
    expect(validateImageFile(new File(['ok'], 'b.jpg', { type: 'image/jpeg' }))).toBeNull()
    expect(validateImageFile(new File(['ok'], 'c.webp', { type: 'image/webp' }))).toBeNull()
    expect(validateImageFile(new File(['x'], 'd.gif', { type: 'image/gif' }))).toBe('请选择 PNG、JPEG 或 WebP 图片。')
    expect(validateImageFile(new File([new Uint8Array(MAX_IMAGE_BYTES + 1)], 'big.png', { type: 'image/png' }))).toBe(
      '图片请控制在 6MB 以内。',
    )
  })

  test('reads file as data URL and extracts first image from DataTransfer', async () => {
    const file = new File(['hello'], 'shot.png', { type: 'image/png' })
    const result = await readImageFile(file)
    expect(result.name).toBe('shot.png')
    expect(result.data).toMatch(/^data:image\/png;base64,/)

    const fakeTransfer = {
      items: [],
      files: [new File(['txt'], 'a.txt', { type: 'text/plain' }), file],
    } as unknown as DataTransfer
    expect(firstImageFromTransfer(fakeTransfer)).toBe(file)
    expect(firstImageFromTransfer(null)).toBeNull()
  })
})
