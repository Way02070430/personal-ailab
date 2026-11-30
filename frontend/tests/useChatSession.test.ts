import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest'
import { ref } from 'vue'
import type { ModelStatus, Provider } from '../src/api'
import { buildExportMarkdown, useChatSession } from '../src/composables/useChatSession'

const readyModel: ModelStatus = {
  provider: 'local',
  ready: true,
  online: true,
  name: 'Qwen3.5-9B',
  model_id: 'qwen3.5-9b',
  quantization: 'Q4_K_M',
  context_size: 32768,
  image_input: true,
  mode: '标准模式',
  active_requests: 0,
  default_output_tokens: 12288,
  max_output_tokens: 16384,
}

function makeSession() {
  const provider = ref<Provider>('local')
  const model = ref<ModelStatus | null>({ ...readyModel })
  const maxTokens = ref(12288)
  const refreshStatus = vi.fn().mockResolvedValue(undefined)
  const switchProviderState = vi.fn((next: Provider) => {
    provider.value = next
    model.value = null
  })
  return {
    provider,
    model,
    refreshStatus,
    switchProviderState,
    session: useChatSession({
      provider,
      model,
      maxTokens,
      refreshStatus,
      switchProviderState,
      onScrollBottom: vi.fn(),
      onResizeInput: vi.fn(),
      onFocusInput: vi.fn(),
    }),
  }
}

beforeEach(() => {
  localStorage.clear()
})

afterEach(() => {
  vi.restoreAllMocks()
})

describe('useChatSession', () => {
  test('streams tokens, updates assistant content, and logs warning when list refresh fails', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined)
    const encoder = new TextEncoder()
    const conv = { id: 'c1', provider: 'local', title: '新问题', created_at: '2026-11-30T00:00:00Z', updated_at: '2026-11-30T00:00:00Z' }
    const assistantMsg = { id: 'a1', role: 'assistant', content: '你好世界', status: 'completed', image_url: null, error: null, metrics: null, created_at: '2026-11-30T00:00:00Z' }
    const sse = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(encoder.encode(`event: meta\ndata: ${JSON.stringify({ conversation: { ...conv, messages: [{ id: 'u1', role: 'user', content: 'hi', status: 'completed', image_url: null, error: null, metrics: null, created_at: conv.created_at }, { ...assistantMsg, content: '', status: 'streaming' }] }, user_id: 'u1', assistant_id: 'a1' })}\n\n`))
        controller.enqueue(encoder.encode(`event: token\ndata: ${JSON.stringify({ delta: '你好' })}\n\n`))
        controller.enqueue(encoder.encode(`event: done\ndata: ${JSON.stringify({ message: assistantMsg, detail: null })}\n\n`))
        controller.close()
      },
    })

    vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(new Response(JSON.stringify(conv), { status: 201 }))
      .mockResolvedValueOnce(new Response(sse, { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ ...conv, messages: [assistantMsg] }), { status: 200 }))
      .mockRejectedValueOnce(new Error('list down'))

    const { session } = makeSession()
    session.draft.value = 'hi'
    await session.send()

    expect(session.selected.value).toBe('c1')
    expect(session.messages.value[0].content).toBe('你好世界')
    expect(session.generating.value).toBe(false)
    expect(warn).toHaveBeenCalledOnce()
  })

  test('validates image file type and size with expected Chinese error messages', async () => {
    const { session } = makeSession()
    const badType = new File(['x'], 'a.gif', { type: 'image/gif' })
    await session.attachFile(badType)
    expect(session.toast.value).toBe('请选择 PNG、JPEG 或 WebP 图片。')
    expect(session.attachment.value).toBeNull()

    const bigFile = new File([new Uint8Array(6 * 1024 * 1024 + 1)], 'big.png', { type: 'image/png' })
    await session.attachFile(bigFile)
    expect(session.toast.value).toBe('图片请控制在 6MB 以内。')
    expect(session.attachment.value).toBeNull()
  })

  test('renames and deletes selected conversation through confirmDialog', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(new Response(null, { status: 204 }))
      .mockResolvedValueOnce(new Response(JSON.stringify([]), { status: 200 }))
      .mockResolvedValueOnce(new Response(null, { status: 204 }))
      .mockResolvedValueOnce(new Response(JSON.stringify([]), { status: 200 }))

    const { session } = makeSession()
    session.selected.value = 'c1'
    session.openDialog('rename')
    session.renameTitle.value = '重命名后'
    await session.confirmDialog()
    expect(session.dialog.value).toBeNull()

    session.openDialog('delete')
    await session.confirmDialog()
    expect(session.selected.value).toBeNull()
    expect(session.toast.value).toBe('对话已删除。')
    expect(fetchMock).toHaveBeenCalledTimes(4)
  })

  test('formats exported markdown with user/assistant sections and image marker', () => {
    const text = buildExportMarkdown('测试标题', [
      { id: '1', role: 'user', content: '看图', status: 'completed', image_url: '/api/images/a.png', error: null, metrics: null, created_at: '' },
      { id: '2', role: 'assistant', content: '回答', status: 'completed', image_url: null, error: null, metrics: null, created_at: '' },
    ])
    expect(text).toContain('# 测试标题')
    expect(text).toContain('## 我\n\n看图\n\n[图片]')
    expect(text).toContain('## Qwen3.5-9B\n\n回答')
  })
})
