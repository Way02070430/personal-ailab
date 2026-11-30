import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest'
import { computed, ref } from 'vue'
import type { Conversation, ModelStatus } from '../src/api'
import { useModelStatus } from '../src/composables/useModelStatus'

const sampleLocal: ModelStatus = {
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

beforeEach(() => {
  localStorage.clear()
})

afterEach(() => {
  vi.restoreAllMocks()
})

describe('useModelStatus', () => {
  test('loads local status and clamps stored budget within model limits', async () => {
    localStorage.setItem('qwen-local-max-tokens', '99999')
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(JSON.stringify(sampleLocal), { status: 200 }),
    )
    const current = ref<Conversation | undefined>(undefined)
    const state = useModelStatus(computed(() => current.value))

    await state.refreshStatus()
    expect(state.model.value?.online).toBe(true)
    expect(state.maxTokens.value).toBe(12288)
    expect(state.statusText.value).toBe('本地模型已就绪')
    expect(state.modelName.value).toBe('Qwen3.5-9B')
  })

  test('persists output limit per provider and updates local mirror', () => {
    const state = useModelStatus(computed(() => undefined))
    state.setLimit(4096)
    expect(state.maxTokens.value).toBe(4096)
    expect(localStorage.getItem('qwen-local-max-tokens')).toBe('4096')
    expect(localStorage.getItem('qwen-max-tokens')).toBe('4096')

    state.switchProviderState('cloud')
    state.setLimit(2048)
    expect(localStorage.getItem('qwen-provider')).toBe('cloud')
    expect(localStorage.getItem('qwen-cloud-max-tokens')).toBe('2048')
    expect(localStorage.getItem('qwen-max-tokens')).toBe('4096')
  })

  test('logs warning and marks offline when refreshStatus fails', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined)
    vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(new Response(JSON.stringify(sampleLocal), { status: 200 }))
      .mockRejectedValueOnce(new Error('network down'))

    const state = useModelStatus(computed(() => undefined))
    await state.refreshStatus()
    expect(state.model.value?.ready).toBe(true)

    await state.refreshStatus()
    expect(state.model.value?.online).toBe(false)
    expect(state.model.value?.ready).toBe(false)
    expect(warn).toHaveBeenCalledOnce()
  })
})
