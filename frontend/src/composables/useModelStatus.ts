import { computed, ref } from 'vue'
import type { ComputedRef } from 'vue'
import { api } from '../api'
import type { Conversation, ModelStatus, Provider } from '../api'

const BUDGET_VERSION = '2'
const OUTPUT_OPTIONS = [1024, 4096, 8192, 12288, 16384]

function initStoredMaxTokens(): number {
  const storedLimit = Number(localStorage.getItem('qwen-max-tokens'))
  const initial =
    localStorage.getItem('qwen-budget-version') === BUDGET_VERSION && OUTPUT_OPTIONS.includes(storedLimit)
      ? storedLimit
      : 12288
  localStorage.setItem('qwen-budget-version', BUDGET_VERSION)
  localStorage.setItem('qwen-max-tokens', String(initial))
  if (!localStorage.getItem('qwen-local-max-tokens')) {
    localStorage.setItem('qwen-local-max-tokens', String(initial))
  }
  return initial
}

export function useModelStatus(current: ComputedRef<Conversation | undefined>) {
  const provider = ref<Provider>(localStorage.getItem('qwen-provider') === 'cloud' ? 'cloud' : 'local')
  const model = ref<ModelStatus | null>(null)
  const maxTokens = ref<number>(initStoredMaxTokens())

  const modelName = computed(() =>
    provider.value === 'local' ? 'Qwen3.5-9B' : current.value?.model_id || model.value?.name || '云端模型',
  )

  const statusText = computed(() => {
    if (provider.value === 'local') return model.value?.online ? '本地模型已就绪' : '本地模型未连接'
    if (!model.value?.ready) return '云端尚未配置完成'
    return model.value?.online ? '云端连接已验证' : '云端待验证'
  })

  async function refreshStatus() {
    const requested = provider.value
    try {
      const data = await api<ModelStatus>(`/status?provider=${requested}`)
      if (provider.value !== requested) return
      model.value = data
      const saved = Number(localStorage.getItem(`qwen-${requested}-max-tokens`))
      maxTokens.value = saved >= 32 && saved <= data.max_output_tokens ? saved : data.default_output_tokens
    } catch (error) {
      console.warn(`Failed to refresh ${requested} model status:`, error)
      if (provider.value === requested) {
        model.value = model.value ? { ...model.value, online: false, ready: false } : null
      }
    }
  }

  function setLimit(value: number) {
    maxTokens.value = value
    localStorage.setItem(`qwen-${provider.value}-max-tokens`, String(value))
    if (provider.value === 'local') localStorage.setItem('qwen-max-tokens', String(value))
  }

  function switchProviderState(next: Provider) {
    provider.value = next
    localStorage.setItem('qwen-provider', next)
    model.value = null
  }

  return { provider, model, maxTokens, modelName, statusText, refreshStatus, setLimit, switchProviderState }
}
