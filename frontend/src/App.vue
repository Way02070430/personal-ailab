<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { renderMarkdown } from './markdown'
import ProviderSettings from './ProviderSettings.vue'
import AccountManager from './AccountManager.vue'
import { Plus, Search, MessageSquare, PanelLeft, X, Send, Square, ImagePlus, Copy, Check,
  MoreHorizontal, Pencil, Trash2, Download, Code2, BookOpen, Terminal, Cpu,
  ChevronDown, RefreshCw, LoaderCircle, CircleAlert, ArrowDown, Cloud, Image as ImageIcon } from '@lucide/vue'
import { api, streamMessage } from './api'
import type { Conversation, Message, ModelStatus, Provider, User } from './api'

defineProps<{ user: User }>()
const emit = defineEmits<{ logout: []; password: [] }>()
const accountsOpen = ref(false)

const conversations = ref<Conversation[]>([])
const selected = ref<string | null>(null)
const messages = ref<Message[]>([])
const model = ref<ModelStatus | null>(null)
const provider = ref<Provider>(localStorage.getItem('qwen-provider') === 'cloud' ? 'cloud' : 'local')
const draft = ref('')
const search = ref('')
const generating = ref(false)
const loading = ref(false)
const sidebarOpen = ref(window.innerWidth > 760)
const infoOpen = ref(false)
const menuOpen = ref(false)
const dialog = ref<'rename' | 'delete' | null>(null)
const renameTitle = ref('')
const toast = ref('')
const copied = ref('')
const attachment = ref<{ name: string; data: string } | null>(null)
const budgetVersion = '2'
const outputOptions = [1024, 4096, 8192, 12288, 16384]
const storedLimit = Number(localStorage.getItem('qwen-max-tokens'))
const maxTokens = ref(localStorage.getItem('qwen-budget-version') === budgetVersion && outputOptions.includes(storedLimit) ? storedLimit : 12288)
localStorage.setItem('qwen-budget-version', budgetVersion)
localStorage.setItem('qwen-max-tokens', String(maxTokens.value))
if (!localStorage.getItem('qwen-local-max-tokens')) localStorage.setItem('qwen-local-max-tokens', String(maxTokens.value))
const textarea = ref<HTMLTextAreaElement>()
const fileInput = ref<HTMLInputElement>()
const scroller = ref<HTMLElement>()
const nearBottom = ref(true)
const controller = ref<AbortController | null>(null)
let statusTimer: ReturnType<typeof setInterval>
let toastTimer: ReturnType<typeof setTimeout>
let streamId: string | null = null
let switchCounter = 0
let renderTimer: ReturnType<typeof setTimeout> | undefined
let pendingText = ''
let pendingAssistantId = ''

function flushTokens() {
  clearTimeout(renderTimer)
  renderTimer = undefined
  const assistant = messages.value.find(item => item.id === pendingAssistantId)
  if (assistant) assistant.content += pendingText
  pendingText = ''
}

const current = computed(() => conversations.value.find(item => item.id === selected.value))
const modelName = computed(() => provider.value === 'local' ? 'Qwen3.5-9B' : current.value?.model_id || model.value?.name || '云端模型')
const statusText = computed(() => provider.value === 'local' ? model.value?.online ? '本地模型已就绪' : '本地模型未连接' : !model.value?.ready ? '云端尚未配置完成' : model.value?.online ? '云端连接已验证' : '云端待验证')
const filtered = computed(() => conversations.value.filter(item => `${item.title} ${item.preview || ''}`.toLowerCase().includes(search.value.toLowerCase())))
const canSend = computed(() => !!(draft.value.trim() || attachment.value) && !!model.value?.ready && (!attachment.value || model.value.image_input) && !loading.value && !generating.value)
const groups = computed(() => {
  const today = new Date().toLocaleDateString()
  const recent = filtered.value.filter(item => new Date(item.updated_at).toLocaleDateString() === today)
  const older = filtered.value.filter(item => new Date(item.updated_at).toLocaleDateString() !== today)
  return [{ label: '今天', items: recent }, { label: '更早的对话', items: older }].filter(group => group.items.length)
})

function notify(text: string) {
  toast.value = text
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => { toast.value = '' }, 4200)
}

async function refreshStatus() {
  const requested = provider.value
  try {
    const data = await api<ModelStatus>(`/status?provider=${requested}`)
    if (provider.value !== requested) return
    model.value = data
    const saved = Number(localStorage.getItem(`qwen-${requested}-max-tokens`))
    maxTokens.value = saved >= 32 && saved <= data.max_output_tokens ? saved : data.default_output_tokens
  }
  catch { if (provider.value === requested) model.value = model.value ? { ...model.value, online: false, ready: false } : null }
}

async function refreshList() { conversations.value = await api<Conversation[]>('/conversations') }

function resizeInput() {
  nextTick(() => {
    if (textarea.value) {
      textarea.value.style.height = 'auto'
      textarea.value.style.height = `${Math.min(textarea.value.scrollHeight, 180)}px`
    }
  })
}

function scrollBottom(force = false) {
  nextTick(() => {
    if (scroller.value && (nearBottom.value || force)) scroller.value.scrollTop = scroller.value.scrollHeight
  })
}

function onScroll() {
  if (scroller.value) nearBottom.value = scroller.value.scrollHeight - scroller.value.scrollTop - scroller.value.clientHeight < 160
}

async function stopGeneration() {
  const id = streamId
  if (!id) return
  try { await api(`/conversations/${id}/stop`, { method: 'POST' }) }
  catch { /* Closing the stream also cancels the upstream request. */ }
  controller.value?.abort()
}

async function selectConversation(id: string) {
  if (id === selected.value) return
  const attempt = ++switchCounter
  if (generating.value) await stopGeneration()
  loading.value = true
  try {
    const data = await api<Conversation>(`/conversations/${id}`)
    if (attempt !== switchCounter) return
    selected.value = id
    messages.value = data.messages || []
    if (provider.value !== data.provider) {
      provider.value = data.provider
      localStorage.setItem('qwen-provider', data.provider)
      model.value = null
      await refreshStatus()
    }
    localStorage.setItem('qwen-conversation', id)
    nearBottom.value = true
    menuOpen.value = false
    if (window.innerWidth <= 760) sidebarOpen.value = false
    scrollBottom(true)
  } catch (error) { notify((error as Error).message) }
  finally { if (attempt === switchCounter) loading.value = false }
}

async function newChat() {
  ++switchCounter
  if (generating.value) await stopGeneration()
  loading.value = false
  selected.value = null
  messages.value = []
  draft.value = ''
  attachment.value = null
  localStorage.removeItem('qwen-conversation')
  if (window.innerWidth <= 760) sidebarOpen.value = false
  resizeInput()
  nextTick(() => textarea.value?.focus())
}

async function chooseProvider(next: Provider) {
  const text = draft.value
  const image = attachment.value
  await newChat()
  provider.value = next
  localStorage.setItem('qwen-provider', next)
  model.value = null
  infoOpen.value = false
  draft.value = text
  attachment.value = image
  await refreshStatus()
  resizeInput()
}

async function send() {
  if (!canSend.value) return
  const content = draft.value.trim()
  const image = attachment.value
  generating.value = true
  const abort = new AbortController()
  controller.value = abort
  let id = selected.value
  let assistantId = ''
  let receivedMeta = false
  try {
    if (!id) {
      const created = await api<Conversation>('/conversations', { method: 'POST', body: JSON.stringify({ provider: provider.value }) })
      id = created.id
      selected.value = id
      conversations.value.unshift(created)
      localStorage.setItem('qwen-conversation', id)
    }
    streamId = id
    draft.value = ''
    attachment.value = null
    resizeInput()
    nearBottom.value = true
    await streamMessage(id, { content, image: image?.data || null, max_tokens: maxTokens.value }, abort.signal, (event) => {
      if (event.name === 'meta') {
        receivedMeta = true
        assistantId = event.data.assistant_id
        if (selected.value === id) messages.value = event.data.conversation.messages || []
        const item = conversations.value.find(item => item.id === id)
        if (item) { item.title = event.data.conversation.title; item.updated_at = event.data.conversation.updated_at }
        scrollBottom(true)
      } else if (event.name === 'token') {
        if (selected.value === id) {
          pendingAssistantId = assistantId
          pendingText += event.data.delta
          if (!renderTimer) renderTimer = setTimeout(() => { flushTokens(); scrollBottom() }, 120)
        }
      } else if (event.name === 'done' || event.name === 'error') {
        flushTokens()
        const index = messages.value.findIndex(item => item.id === assistantId)
        if (selected.value === id && index >= 0) messages.value[index] = event.data.message
        if (event.data.detail) notify(event.data.detail)
        scrollBottom()
      }
    })
  } catch (error) {
    if ((error as Error).name !== 'AbortError') notify((error as Error).message)
    if (!receivedMeta) { draft.value = content; attachment.value = image; resizeInput() }
  } finally {
    flushTokens()
    if (id && selected.value === id) {
      try {
        const restored = await api<Conversation>(`/conversations/${id}`)
        if (selected.value === id) messages.value = restored.messages || []
      }
      catch { /* Keep the received text visible when the backend is unavailable. */ }
    }
    generating.value = false
    streamId = null
    controller.value = null
    try { await refreshList() } catch { /* The next successful request refreshes the list. */ }
    scrollBottom()
    nextTick(() => textarea.value?.focus())
  }
}

function onKey(event: KeyboardEvent) {
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
    event.preventDefault()
    if (canSend.value) send()
  }
}

async function chooseImage(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  if (!['image/png', 'image/jpeg', 'image/webp'].includes(file.type)) return notify('请选择 PNG、JPEG 或 WebP 图片。')
  if (file.size > 6 * 1024 * 1024) return notify('图片请控制在 6MB 以内。')
  const reader = new FileReader()
  reader.onload = () => { attachment.value = { name: file.name, data: String(reader.result) }; textarea.value?.focus() }
  reader.onerror = () => notify('图片读取失败，请重新选择。')
  reader.readAsDataURL(file)
}

function fillPrompt(kind: string) {
  const prompts: Record<string, string> = {
    code: '请帮我逐步解释下面这段代码的思路和关键调用：\n\n',
    concept: '请用直观的例子解释 KV cache 的原理、收益和显存开销。',
    debug: '请帮我分析这个报错，并给出逐步排查的方法：\n\n',
  }
  if (kind === 'image') fileInput.value?.click()
  else { draft.value = prompts[kind] || ''; resizeInput(); textarea.value?.focus() }
}

async function copyMessage(message: Message) {
  try {
    await navigator.clipboard.writeText(message.content)
    copied.value = message.id
    setTimeout(() => { copied.value = '' }, 1800)
  } catch { notify('复制失败，请手动选择文本。') }
}

function exportChat() {
  if (!messages.value.length) return
  const text = `# ${current.value?.title || '对话'}\n\n` + messages.value.map(item => `## ${item.role === 'user' ? '我' : 'Qwen3.5-9B'}\n\n${item.content}${item.image_url ? '\n\n[图片]' : ''}`).join('\n\n')
  const url = URL.createObjectURL(new Blob([text], { type: 'text/markdown;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = `${(current.value?.title || '对话').replace(/[<>:"/\\|?*]/g, '_')}.md`
  link.click()
  URL.revokeObjectURL(url)
  menuOpen.value = false
}

function openDialog(type: 'rename' | 'delete') {
  dialog.value = type
  renameTitle.value = current.value?.title || ''
  menuOpen.value = false
  nextTick(() => document.querySelector<HTMLInputElement>('.dialog-input')?.focus())
}

async function confirmDialog() {
  if (!selected.value) return
  try {
    if (dialog.value === 'rename') {
      if (!renameTitle.value.trim()) return
      await api(`/conversations/${selected.value}`, { method: 'PATCH', body: JSON.stringify({ title: renameTitle.value.trim() }) })
    } else {
      if (generating.value) await stopGeneration()
      await api(`/conversations/${selected.value}`, { method: 'DELETE' })
      await newChat()
      notify('对话已删除。')
    }
    dialog.value = null
    await refreshList()
  } catch (error) { notify((error as Error).message) }
}

function setLimit(value: number) { maxTokens.value = value; localStorage.setItem(`qwen-${provider.value}-max-tokens`, String(value)); if (provider.value === 'local') localStorage.setItem('qwen-max-tokens', String(value)) }
function closeOnEscape(event: KeyboardEvent) { if (event.key === 'Escape') { infoOpen.value = false; accountsOpen.value = false; dialog.value = null; menuOpen.value = false } }

let returnFocus: HTMLElement | null = null
watch(() => infoOpen.value || !!dialog.value, async open => {
  if (open) {
    returnFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null
    await nextTick()
    document.querySelector<HTMLElement>('.modal-overlay input, .modal-overlay button')?.focus()
  } else returnFocus?.focus()
})

onMounted(async () => {
  document.addEventListener('keydown', closeOnEscape)
  await Promise.allSettled([refreshList(), refreshStatus()])
  const previous = localStorage.getItem('qwen-conversation')
  if (previous && conversations.value.some(item => item.id === previous)) await selectConversation(previous)
  statusTimer = setInterval(refreshStatus, 30000)
})
onBeforeUnmount(() => { clearInterval(statusTimer); clearTimeout(toastTimer); clearTimeout(renderTimer); controller.value?.abort(); document.removeEventListener('keydown', closeOnEscape) })
</script>

<template>
  <div class="workspace" :class="{ 'sidebar-hidden': !sidebarOpen }">
    <button v-if="sidebarOpen" class="mobile-scrim" aria-label="收起侧边栏" @click="sidebarOpen = false"></button>
    <aside class="sidebar" :class="{ open: sidebarOpen }">
      <div class="brand"><span class="brand-symbol">q<span></span></span><span>Qwen<span class="brand-light">Lab</span></span><span class="brand-local">LOCAL</span></div>
      <button class="new-chat" @click="newChat"><Plus :size="18" />新建对话<kbd>＋</kbd></button>
      <label class="search-box"><Search :size="16" /><input v-model="search" aria-label="搜索历史对话" placeholder="搜索对话" /><span v-if="search" class="clear-search" @click="search = ''"><X :size="14" /></span></label>
      <div class="history-scroll">
        <div class="history-heading">我的对话 <span>{{ conversations.length }}</span></div>
        <template v-if="filtered.length">
          <section v-for="group in groups" :key="group.label" class="history-group">
            <h2>{{ group.label }}</h2>
            <button v-for="item in group.items" :key="item.id" class="conversation-item" :class="{ selected: selected === item.id }" :title="item.title" @click="selectConversation(item.id)"><MessageSquare :size="16" /><span>{{ item.title }}</span><span v-if="selected === item.id" class="selected-mark"></span></button>
          </section>
        </template>
        <div v-else class="history-empty"><MessageSquare :size="24" /><p>{{ search ? '没有找到相关对话' : '想法从这里积累' }}</p><span>{{ search ? '换个关键词试试' : '开始聊天后，记录会保存在这里' }}</span></div>
      </div>
      <button class="sidebar-model" @click="infoOpen = true"><span class="model-mini"><Cloud v-if="provider === 'cloud'" :size="18" /><Cpu v-else :size="18" /></span><span class="sidebar-model-text"><strong>{{ modelName }}</strong><small><i :class="{ offline: !model?.ready }"></i>{{ statusText }}</small></span><ChevronDown :size="15" /></button>
      <div class="account-controls"><button v-if="user.role === 'admin'" @click="accountsOpen = true">账号管理</button><button @click="emit('password')">修改密码</button><button @click="emit('logout')">退出登录</button></div>
      <div class="sidebar-footer"><span class="profile-avatar">{{ user.username[0]?.toUpperCase() }}</span><span>{{ user.username }}</span><span class="local-tag">{{ user.role === 'admin' ? '管理员' : '同学' }}</span></div>
    </aside>

    <main class="main-panel">
      <header class="topbar">
        <div class="topbar-left"><button class="icon-button sidebar-toggle" :aria-label="sidebarOpen ? '收起侧边栏' : '展开侧边栏'" @click="sidebarOpen = !sidebarOpen"><PanelLeft :size="19" /></button><span class="topbar-divider"></span><span class="page-title">{{ current?.title || '新的对话' }}</span></div>
        <div class="topbar-right"><span class="connection-tag" :class="{ offline: !model?.ready }"><i></i>{{ provider === 'cloud' ? '云端模式' : model?.online ? '本地运行' : '等待连接' }}</span><div v-if="selected" class="conversation-menu"><button class="icon-button" aria-label="对话操作" :aria-expanded="menuOpen" @click="menuOpen = !menuOpen"><MoreHorizontal :size="20" /></button><div v-if="menuOpen" class="dropdown-menu"><button @click="openDialog('rename')"><Pencil :size="15" />重命名</button><button :disabled="!messages.length" @click="exportChat"><Download :size="15" />导出 Markdown</button><button class="danger" @click="openDialog('delete')"><Trash2 :size="15" />删除对话</button></div></div></div>
      </header>

      <section ref="scroller" class="chat-scroll" @scroll="onScroll">
        <div v-if="loading" class="loading-state"><LoaderCircle class="spin" :size="24" /><span>正在读取对话</span></div>
        <div v-else-if="!messages.length" class="welcome">
          <div class="welcome-eyebrow"><span class="eyebrow-line"></span>YOUR PERSONAL AI WORKSPACE</div>
          <div class="welcome-mark"><span class="brand-symbol">q<span></span></span><span class="spark spark-one"></span><span class="spark spark-two"></span></div>
          <h1>从一个问题开始。</h1>
          <p class="welcome-intro">和 AI 一起读代码、理清概念、解决问题。</p>
          <div class="starter-cards">
            <button class="starter-card" @click="fillPrompt('code')"><span class="starter-icon blue"><Code2 :size="21" /></span><strong>读懂一段代码</strong><span>拆解思路与关键调用</span><Plus :size="16" class="starter-plus" /></button>
            <button class="starter-card" @click="fillPrompt('concept')"><span class="starter-icon green"><BookOpen :size="21" /></span><strong>解释一个概念</strong><span>从例子出发，理解原理</span><Plus :size="16" class="starter-plus" /></button>
            <button class="starter-card" @click="fillPrompt('debug')"><span class="starter-icon amber"><Terminal :size="21" /></span><strong>一起定位报错</strong><span>整理线索，逐步排查</span><Plus :size="16" class="starter-plus" /></button>
            <button class="starter-card" @click="fillPrompt('image')"><span class="starter-icon violet"><ImageIcon :size="21" /></span><strong>看图提问</strong><span>上传截图或技术示意图</span><Plus :size="16" class="starter-plus" /></button>
          </div>
          <div class="welcome-capabilities"><span>{{ provider === 'local' ? '9B 参数' : '云端 API' }}</span><b>·</b><span>{{ ((model?.context_size || 32768) / 1024).toFixed(0) }}K 上下文</span><b>·</b><span>{{ model?.image_input ? '文字与图片' : '文字输入' }}</span></div>
        </div>

        <div v-else class="message-list">
          <div class="conversation-start"><span></span>{{ provider === 'cloud' ? '云端推理 · 记录保存在当前平台' : '对话保存在当前平台' }}<span></span></div>
          <article v-for="message in messages" :key="message.id" class="message" :class="message.role">
            <template v-if="message.role === 'user'"><div class="user-content"><img v-if="message.image_url" :src="message.image_url" class="message-image" alt="本轮上传的图片" /><p v-if="message.content">{{ message.content }}</p><span v-else class="image-label">图片提问</span></div><span class="user-avatar">我</span></template>
            <template v-else>
              <span class="assistant-avatar"><span class="brand-symbol">q<span></span></span></span>
              <div class="assistant-content"><div class="assistant-heading"><strong>{{ message.metrics?.response_source === "runtime" ? "平台" : message.metrics?.model_name || (provider === 'cloud' ? modelName : 'Qwen3.5') }}</strong><span>{{ message.metrics?.response_source === "runtime" ? "运行状态说明" : (message.metrics?.provider || provider) === 'cloud' ? '云端模型' : '本地模型' }}</span><span v-if="message.status === 'streaming'" class="generating-label"><i></i>正在生成</span></div>
                <div v-if="message.content" class="markdown" :class="{ streaming: message.status === 'streaming' }" v-html="renderMarkdown(message.content)"></div>
                <div v-else-if="message.status === 'streaming'" class="thinking-dots" aria-label="正在等待回答"><i></i><i></i><i></i></div>
                <p v-if="message.status === 'error'" class="message-error"><CircleAlert :size="16" />{{ message.error || '生成失败，请重试。' }}</p>
                <div v-if="message.status !== 'streaming'" class="message-footer"><button v-if="message.content" class="copy-button" :aria-label="copied === message.id ? '已复制' : '复制回答'" @click="copyMessage(message)"><Check v-if="copied === message.id" :size="15" /><Copy v-else :size="15" /></button><span v-if="message.status === 'stopped'" class="stopped-label">已停止生成</span><span v-if="message.metrics?.finish_reason === 'length'" class="stopped-label">已达输出上限，可继续提问</span><template v-if="message.metrics?.tokens_per_second"><span>{{ message.metrics.tokens_per_second.toFixed(1) }} token/s</span><span class="metric-separator">·</span><span>{{ message.metrics.output_tokens }} tokens</span></template><span v-else-if="message.metrics?.output_tokens != null">输出 {{ message.metrics.output_tokens }} tokens</span><span v-if="message.metrics?.provider === 'cloud' && message.metrics.input_tokens != null">输入 {{ message.metrics.input_tokens }} tokens</span><span v-if="message.metrics?.first_token_ms && message.status === 'completed'" class="first-token">首字 {{ (message.metrics.first_token_ms / 1000).toFixed(2) }}s</span></div>
              </div>
            </template>
          </article>
        </div>
      </section>

      <div class="composer-area" :class="{ 'has-messages': messages.length }">
        <button v-if="!nearBottom && messages.length" class="scroll-bottom" aria-label="滚动到最新消息" @click="scrollBottom(true)"><ArrowDown :size="17" /></button>
        <div v-if="model && !model.ready" class="offline-banner"><CircleAlert :size="16" /><span>{{ provider === 'cloud' ? '云端尚未配置完成，请先设置连接。' : '模型暂未连接，可以先写下你的问题。' }}</span><button @click="provider === 'cloud' ? infoOpen = true : refreshStatus()"><RefreshCw :size="14" />{{ provider === 'cloud' ? '配置连接' : '重新连接' }}</button></div><p v-if="provider === 'cloud'" class="cloud-chat-notice">发送后，当前问题及此会话历史会交给配置的云端服务处理。</p><p v-if="attachment && !model?.image_input" class="provider-error">此模型未配置识图能力，请移除图片或切换模型。</p>
        <div class="composer" :class="{ focused: false, busy: generating }">
          <div v-if="attachment" class="attachment-preview"><img :src="attachment.data" alt="待发送图片预览" /><div><strong>{{ attachment.name }}</strong><span>图片已准备好</span></div><button class="icon-button" aria-label="移除图片" @click="attachment = null"><X :size="16" /></button></div>
          <textarea ref="textarea" v-model="draft" aria-label="输入问题" placeholder="有什么想一起弄明白的？" rows="1" maxlength="20000" @input="resizeInput" @keydown="onKey"></textarea>
          <div class="composer-toolbar"><div class="composer-tools"><button class="icon-button attach-button" aria-label="添加图片" title="添加图片（PNG / JPEG / WebP，最大 6MB）" :disabled="generating || !model?.image_input" @click="fileInput?.click()"><ImagePlus :size="20" /></button><span class="composer-tool-divider"></span><button class="model-chip" @click="infoOpen = true"><Cloud v-if="provider === 'cloud'" :size="14" /><Cpu v-else :size="14" /><span>{{ modelName }}</span><ChevronDown :size="13" /></button></div><div class="send-tools"><span class="keyboard-hint">Enter 发送</span><button v-if="generating" class="send-button stop-button" aria-label="停止生成" title="停止生成" @click="stopGeneration"><Square :size="17" fill="currentColor" /></button><button v-else class="send-button" aria-label="发送消息" title="发送消息" :disabled="!canSend" @click="send"><Send :size="18" /></button></div></div>
        </div>
        <div class="composer-caption"><span>内容由 AI 生成，请核实重要信息。</span><span>Shift + Enter 换行</span></div>
      </div>
      <input ref="fileInput" type="file" accept="image/png,image/jpeg,image/webp" hidden @change="chooseImage" />
    </main>

    <Transition name="toast"><div v-if="toast" class="toast-message" role="status"><CircleAlert :size="17" />{{ toast }}</div></Transition>
    <div v-if="infoOpen" class="modal-overlay" @click.self="infoOpen = false"><ProviderSettings :provider="provider" :output-limit="maxTokens" :admin="user.role === 'admin'" @close="infoOpen = false" @choose="chooseProvider" @limit="setLimit" @updated="refreshStatus" /></div>
    <div v-if="accountsOpen" class="modal-overlay" @click.self="accountsOpen = false"><AccountManager @close="accountsOpen = false" /></div>
    <div v-if="dialog" class="modal-overlay" @click.self="dialog = null"><section class="confirm-dialog" role="dialog" aria-modal="true" aria-labelledby="confirm-title"><h2 id="confirm-title">{{ dialog === 'rename' ? '重命名对话' : '删除这段对话？' }}</h2><input v-if="dialog === 'rename'" v-model="renameTitle" class="dialog-input" aria-label="对话标题" maxlength="80" @keydown.enter="confirmDialog" /><p v-else>这段对话及其中的图片会从平台删除，无法恢复。</p><div class="dialog-actions"><button @click="dialog = null">取消</button><button :class="{ destructive: dialog === 'delete' }" @click="confirmDialog">{{ dialog === 'rename' ? '保存' : '删除对话' }}</button></div></section></div>
  </div>
</template>
