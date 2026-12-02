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
  default_output_tokens: null,
  max_output_tokens: null,
}

beforeEach(() => {
  localStorage.clear()
})

afterEach(() => {
  vi.restoreAllMocks()
})

describe('useModelStatus', () => {
  test('defaults to unlimited and resets legacy v2 cached budgets on upgrade', async () => {
    localStorage.setItem('qwen-budget-version', '2')
    localStorage.setItem('qwen-local-max-tokens', '12288')
    localStorage.setItem('qwen-cloud-max-tokens', '2048')
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(JSON.stringify(sampleLocal), { status: 200 }),
    )
    const current = ref<Conversation | undefined>(undefined)
    const state = useModelStatus(computed(() => current.value))

    await state.refreshStatus()
    expect(state.model.value?.online).toBe(true)
    expect(state.maxTokens.value).toBeNull()
    expect(state.statusText.value).toBe('本地模型已就绪')
    expect(state.modelName.value).toBe('Qwen3.5-9B')
    expect(localStorage.getItem('qwen-cloud-max-tokens')).toBeNull()
  })

  test('clamps stored budget only when server sets max_output_tokens', async () => {
    localStorage.setItem('qwen-budget-version', '3')
    localStorage.setItem('qwen-local-max-tokens', '32768')
    vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(new Response(JSON.stringify(sampleLocal), { status: 200 }))
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({ ...sampleLocal, default_output_tokens: 12288, max_output_tokens: 16384 }),
          { status: 200 },
        ),
      )

    const state = useModelStatus(computed(() => undefined))
    await state.refreshStatus()
    expect(state.maxTokens.value).toBe(32768)

    await state.refreshStatus()
    expect(state.maxTokens.value).toBe(12288)
  })

  test('persists explicit and unlimited output limits per provider', () => {
    const state = useModelStatus(computed(() => undefined))
    state.setLimit(4096)
    expect(state.maxTokens.value).toBe(4096)
    expect(localStorage.getItem('qwen-local-max-tokens')).toBe('4096')
    expect(localStorage.getItem('qwen-max-tokens')).toBe('4096')

    state.setLimit(null)
    expect(state.maxTokens.value).toBeNull()
    expect(localStorage.getItem('qwen-local-max-tokens')).toBe('unlimited')
    expect(localStorage.getItem('qwen-max-tokens')).toBe('unlimited')

    state.switchProviderState('cloud')
    state.setLimit(32768)
    expect(localStorage.getItem('qwen-provider')).toBe('cloud')
    expect(localStorage.getItem('qwen-cloud-max-tokens')).toBe('32768')
    expect(localStorage.getItem('qwen-max-tokens')).toBe('unlimited')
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
