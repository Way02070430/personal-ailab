import { computed, ref } from 'vue'
import type { Ref } from 'vue'
import { api } from '../api'
import type { Conversation, ModelStatus, Provider } from '../api'

const BUDGET_VERSION = '3'
const UNLIMITED_VALUE = 'unlimited'

function parseStoredLimit(raw: string | null): number | null | undefined {
  if (raw === null) return undefined
  if (raw === UNLIMITED_VALUE) return null
  const parsed = Number(raw)
  return Number.isInteger(parsed) && parsed >= 32 ? parsed : undefined
}

function initStoredMaxTokens(): number | null {
  if (localStorage.getItem('qwen-budget-version') !== BUDGET_VERSION) {
    localStorage.setItem('qwen-budget-version', BUDGET_VERSION)
    localStorage.removeItem('qwen-max-tokens')
    localStorage.removeItem('qwen-local-max-tokens')
    localStorage.removeItem('qwen-cloud-max-tokens')
    return null
  }
  const parsed = parseStoredLimit(
    localStorage.getItem('qwen-local-max-tokens') ?? localStorage.getItem('qwen-max-tokens'),
  )
  return parsed ?? null
}

export function useModelStatus(current: Ref<Conversation | undefined>) {
  const provider = ref<Provider>(localStorage.getItem('qwen-provider') === 'cloud' ? 'cloud' : 'local')
  const model = ref<ModelStatus | null>(null)
  const maxTokens = ref<number | null>(initStoredMaxTokens())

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
      const saved = parseStoredLimit(localStorage.getItem(`qwen-${requested}-max-tokens`))
      if (saved === undefined) {
        maxTokens.value = data.default_output_tokens
      } else if (saved === null) {
        maxTokens.value = null
      } else {
        maxTokens.value =
          data.max_output_tokens === null || saved <= data.max_output_tokens
            ? saved
            : data.default_output_tokens
      }
    } catch (error) {
      console.warn(`Failed to refresh ${requested} model status:`, error)
      if (provider.value === requested) {
        model.value = model.value ? { ...model.value, online: false, ready: false } : null
      }
    }
  }

  function setLimit(value: number | null) {
    maxTokens.value = value
    const serialized = value === null ? UNLIMITED_VALUE : String(value)
    localStorage.setItem(`qwen-${provider.value}-max-tokens`, serialized)
    if (provider.value === 'local') localStorage.setItem('qwen-max-tokens', serialized)
  }

  function switchProviderState(next: Provider) {
    provider.value = next
    localStorage.setItem('qwen-provider', next)
    model.value = null
  }

  return { provider, model, maxTokens, modelName, statusText, refreshStatus, setLimit, switchProviderState }
}
