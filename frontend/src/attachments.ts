export const IMAGE_TYPES = ['image/png', 'image/jpeg', 'image/webp'] as const
export const MAX_IMAGE_BYTES = 6 * 1024 * 1024

export interface Attachment {
  name: string
  data: string
}

export function validateImageFile(file: File): string | null {
  if (!IMAGE_TYPES.includes(file.type as (typeof IMAGE_TYPES)[number])) {
    return '请选择 PNG、JPEG 或 WebP 图片。'
  }
  if (file.size > MAX_IMAGE_BYTES) {
    return '图片请控制在 6MB 以内。'
  }
  return null
}

export function readImageFile(file: File): Promise<Attachment> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve({ name: file.name || 'image.png', data: String(reader.result) })
    reader.onerror = () => reject(new Error('图片读取失败，请重新选择。'))
    reader.readAsDataURL(file)
  })
}

export function firstImageFromTransfer(data: DataTransfer | null): File | null {
  if (!data) return null
  if (data.items?.length) {
    for (const item of Array.from(data.items)) {
      if (item.kind === 'file' && item.type.startsWith('image/')) {
        const file = item.getAsFile()
        if (file) return file
      }
    }
  }
  if (data.files?.length) {
    return Array.from(data.files).find((file) => file.type.startsWith('image/')) || null
  }
  return null
}
