<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { Cloud, Cpu, RefreshCw, Copy, Check, LoaderCircle } from '@lucide/vue'
import { api } from './api'
import type { CloudConfig, ModelStatus, Provider } from './api'
import ModalShell from './components/ModalShell.vue'

const props = defineProps<{ provider: Provider; outputLimit: number | null; admin: boolean }>()
const emit = defineEmits<{ close: []; choose: [provider: Provider]; limit: [limit: number | null]; updated: [] }>()
const PRESET_LIMITS = [1024, 4096, 8192, 12288, 16384, 32768, 65536]
const tab = ref<Provider>(props.provider)
const local = ref<ModelStatus | null>(null)
const cloud = ref<CloudConfig>({
  base_url: '',
  model_id: '',
  name: '云端模型',
  context_size: 32768,
  default_output_tokens: null,
  max_output_tokens: null,
  image_input: false,
  include_usage: true,
  thinking_mode: 'default',
})
const baseline = ref('')
const busy = ref(false)
const loaded = ref(false)
const error = ref('')
const copied = ref(false)
const command = ref('')
const credentialLocation = ref('平台部署环境终端')

function normalizeOptionalInt(value: number | string | null | undefined): number | null {
  if (value === '' || value === null || value === undefined) return null
  const parsed = Number(value)
  return Number.isFinite(parsed) && parsed > 0 ? Math.trunc(parsed) : null
}

const fields = () => ({
  base_url: cloud.value.base_url,
  model_id: cloud.value.model_id,
  name: cloud.value.name,
  context_size: cloud.value.context_size,
  default_output_tokens: normalizeOptionalInt(cloud.value.default_output_tokens),
  max_output_tokens: normalizeOptionalInt(cloud.value.max_output_tokens),
  image_input: cloud.value.image_input,
  include_usage: cloud.value.include_usage,
  thinking_mode: cloud.value.thinking_mode,
})
const dirty = computed(() => baseline.value !== JSON.stringify(fields()))
const limits = computed(() => {
  const cap = tab.value === 'local' ? (local.value?.max_output_tokens ?? null) : normalizeOptionalInt(cloud.value.max_output_tokens)
  const ctx = tab.value === 'local' ? (local.value?.context_size || 32768) : (cloud.value.context_size || 32768)
  const ceiling = cap ?? ctx
  const extras = [props.outputLimit, cap].filter((value): value is number => typeof value === 'number' && value >= 32)
  return [...new Set([...PRESET_LIMITS, ...extras])]
    .filter((value) => value <= ceiling)
    .sort((a, b) => a - b)
})

function onLimitChange(event: Event) {
  const raw = (event.target as HTMLSelectElement).value
  emit('limit', raw === '' ? null : Number(raw))
}

async function load() {
  busy.value = true
  error.value = ''
  try {
    const [cloudData, localData] = await Promise.all([api<CloudConfig>('/cloud'), api<ModelStatus>('/status')])
    command.value = cloudData.credential_command || ''
    credentialLocation.value = cloudData.credential_location || '平台部署环境终端'
    if (!loaded.value || !dirty.value) {
      cloud.value = cloudData
      baseline.value = JSON.stringify(fields())
    } else {
      cloud.value.key_set = cloudData.key_set
      cloud.value.ready = cloudData.ready
      cloud.value.connection = cloudData.connection
    }
    local.value = localData
    loaded.value = true
    emit('updated')
  } catch (cause) {
    error.value = (cause as Error).message
  } finally {
    busy.value = false
  }
}

async function save() {
  busy.value = true
  error.value = ''
  try {
    cloud.value = await api<CloudConfig>('/cloud', { method: 'PUT', body: JSON.stringify(fields()) })
    baseline.value = JSON.stringify(fields())
    emit('updated')
  } catch (cause) {
    error.value = (cause as Error).message
  } finally {
    busy.value = false
  }
}

async function test() {
  busy.value = true
  error.value = ''
  try {
    cloud.value = await api<CloudConfig>('/cloud/test', { method: 'POST' })
    baseline.value = JSON.stringify(fields())
    emit('updated')
  } catch (cause) {
    error.value = (cause as Error).message
  } finally {
    busy.value = false
  }
}

async function copyCommand() {
  try {
    await navigator.clipboard.writeText(command.value)
    copied.value = true
  } catch (cause) {
    console.warn('Copy command failed:', cause)
    error.value = '复制失败，请手动复制命令。'
  }
}

onMounted(load)
</script>

<template>
  <ModalShell title="模型与连接" subtitle="选择计算发生的位置" labelledby="provider-title" close-label="关闭模型设置" size="md" @close="emit('close')">
    <div class="provider-tabs" role="tablist" aria-label="模型服务">
      <button role="tab" :aria-selected="tab === 'local'" :class="{ active: tab === 'local' }" @click="tab = 'local'">
        <Cpu :size="17" />本地模型
      </button>
      <button role="tab" :aria-selected="tab === 'cloud'" :class="{ active: tab === 'cloud' }" @click="tab = 'cloud'">
        <Cloud :size="17" />云端模型
      </button>
    </div>
    <p v-if="error" class="provider-error" role="alert">{{ error }}</p>
    <div v-if="!loaded" class="provider-loading"><LoaderCircle class="spin" :size="20" />正在读取配置</div>
    <template v-else-if="tab === 'local'">
      <h3>Qwen3.5-9B</h3>
      <p class="provider-description">使用平台连接的 GPU 推理服务，对话保存在当前平台。</p>
      <dl class="provider-facts">
        <div><dt>运行状态</dt><dd>{{ local?.online ? '已就绪' : '未连接' }}</dd></div>
        <div><dt>量化</dt><dd>Q4_K_M</dd></div>
        <div><dt>上下文</dt><dd>{{ local?.context_size.toLocaleString() }} tokens</dd></div>
        <div><dt>图片识别</dt><dd>{{ local?.image_input ? '服务已确认启用' : '当前未启用' }}</dd></div>
      </dl>
    </template>
    <template v-else-if="!admin">
      <h3>{{ cloud.name }}</h3>
      <p class="provider-description">连接由管理员配置。发送问题时，此会话的内容将交给云端服务处理。</p>
      <dl class="provider-facts">
        <div><dt>模型</dt><dd>{{ cloud.model_id || '尚未配置' }}</dd></div>
        <div><dt>单次输出上限</dt><dd>{{ cloud.max_output_tokens === null ? '不限（服务商默认）' : `${cloud.max_output_tokens.toLocaleString()} tokens` }}</dd></div>
        <div><dt>图片输入</dt><dd>{{ cloud.image_input ? '已配置支持' : '未启用' }}</dd></div>
      </dl>
    </template>
    <form v-else class="cloud-form" @submit.prevent="save">
      <p class="provider-description">支持 Bearer 密钥和流式 Chat Completions 的兼容服务。请按服务商文档填写。</p>
      <label>显示名称<input v-model="cloud.name" required maxlength="80" placeholder="我的云端模型" /></label>
      <label>API Base URL<input v-model="cloud.base_url" type="url" required placeholder="https://api.example.com/v1" autocomplete="off" /></label>
      <label>模型名称<input v-model="cloud.model_id" required maxlength="200" placeholder="服务商提供的 model ID" autocomplete="off" /></label>
      <div class="cloud-fields-row">
        <label>上下文 tokens<input v-model.number="cloud.context_size" type="number" min="1024" max="2000000" required /></label>
        <label>最大输出 tokens（可选）<input v-model="cloud.max_output_tokens" type="number" min="32" max="2000000" placeholder="留空表示不限" /></label>
      </div>
      <label>默认输出预算（可选）<input v-model="cloud.default_output_tokens" type="number" min="32" :max="cloud.max_output_tokens ?? 2000000" placeholder="留空表示不限" /></label>
      <label class="cloud-checkbox"><input v-model="cloud.image_input" type="checkbox" />此模型支持图片输入（由服务商文档确认）</label>
      <label class="cloud-checkbox"><input v-model="cloud.include_usage" type="checkbox" />请求流式用量统计（stream_options）</label>
      <label>
        思考模式（服务商支持时）
        <select v-model="cloud.thinking_mode">
          <option value="default">服务商默认，不发送额外参数</option>
          <option value="disabled">关闭思考 · 适用于 DeepSeek</option>
          <option value="enabled">开启思考 · 适用于 DeepSeek</option>
        </select>
      </label>
      <div class="cloud-actions">
        <button class="provider-secondary" type="button" :disabled="busy" @click="load"><RefreshCw :size="14" />刷新配置</button>
        <button class="provider-primary" type="submit" :disabled="busy || !dirty">保存配置</button>
      </div>
      <div class="credential-box">
        <strong>后端密钥：{{ cloud.key_set ? '已配置' : '未配置' }}</strong>
        <p>先保存连接，再在{{ credentialLocation }}运行以下命令，按提示隐藏输入密钥。</p>
        <code>{{ command }}</code>
        <button type="button" class="provider-secondary" @click="copyCommand">
          <Check v-if="copied" :size="14" /><Copy v-else :size="14" />{{ copied ? '已复制命令' : '复制密钥配置命令' }}
        </button>
      </div>
      <div class="cloud-check">
        <button type="button" class="provider-secondary" :disabled="busy || dirty || !cloud.ready" @click="test">{{ busy ? '处理中…' : '测试连接' }}</button>
        <p v-if="cloud.connection" :class="{ 'provider-error': !cloud.connection.ok }">{{ cloud.connection.message }}</p>
        <p v-else>测试只读取模型列表，不发送聊天内容。</p>
      </div>
    </form>
    <div v-if="loaded && tab === provider" class="provider-output">
      <label for="response-limit">当前对话输出上限</label>
      <select id="response-limit" :value="outputLimit === null ? '' : String(outputLimit)" @change="onLimitChange">
        <option value="">不限（模型默认）</option>
        <option v-for="limit in limits" :key="limit" :value="String(limit)">{{ limit.toLocaleString() }} tokens</option>
      </select>
      <p>默认不限制单次输出长度，由模型或服务商自行结束；也可按需手选上限。</p>
    </div>
    <div v-if="loaded" class="provider-switch">
      <p v-if="tab !== provider">
        切换会新建对话，当前会话保留。
        <template v-if="tab === 'cloud'">云端会把新会话的问题及后续历史发送到配置的服务，可能产生服务商费用。</template>
        <template v-else>新会话将使用本地模型处理。</template>
      </p>
      <button v-if="tab !== provider" class="provider-primary" :disabled="busy || (tab === 'cloud' && (dirty || !cloud.ready))" @click="emit('choose', tab)">
        使用{{ tab === 'cloud' ? '云端' : '本地' }}模型并新建对话
      </button>
      <button v-else class="provider-primary" @click="emit('close')">完成</button>
    </div>
  </ModalShell>
</template>
