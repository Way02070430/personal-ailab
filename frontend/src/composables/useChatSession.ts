import { computed, ref } from 'vue'
import type { ComputedRef, Ref } from 'vue'
import { api, streamMessage } from '../api'
import type { Conversation, Message, ModelStatus, Provider, SseEvent } from '../api'

export interface ChatAttachment {
  name: string
  data: string
}

export interface ChatSessionDeps {
  provider: Ref<Provider>
  model: Ref<ModelStatus | null>
  maxTokens: Ref<number>
  refreshStatus: () => Promise<void>
  switchProviderState: (next: Provider) => void
  onScrollBottom: (force?: boolean) => void
  onResizeInput: () => void
  onFocusInput: () => void
  onCloseMobileSidebar?: () => void
}

interface SessionCore {
  conversations: Ref<Conversation[]>
  selected: Ref<string | null>
  messages: Ref<Message[]>
  draft: Ref<string>
  search: Ref<string>
  generating: Ref<boolean>
  loading: Ref<boolean>
  dialog: Ref<'rename' | 'delete' | null>
  renameTitle: Ref<string>
  toast: Ref<string>
  copied: Ref<string>
  attachment: Ref<ChatAttachment | null>
  controller: Ref<AbortController | null>
  current: ComputedRef<Conversation | undefined>
  canSend: ComputedRef<boolean>
  notify: (text: string) => void
  refreshList: () => Promise<void>
}

interface StreamRuntime {
  streamId: string | null
  renderTimer: ReturnType<typeof setTimeout> | undefined
  pendingText: string
  pendingAssistantId: string
}

export function buildExportMarkdown(title: string, items: Message[]): string {
  const header = `# ${title || '对话'}\n\n`
  const body = items
    .map((item) => `## ${item.role === 'user' ? '我' : 'Qwen3.5-9B'}\n\n${item.content}${item.image_url ? '\n\n[图片]' : ''}`)
    .join('\n\n')
  return header + body
}

function groupConversations(items: Conversation[]): Array<{ label: string; items: Conversation[] }> {
  const today = new Date().toLocaleDateString()
  const recent = items.filter((item) => new Date(item.updated_at).toLocaleDateString() === today)
  const older = items.filter((item) => new Date(item.updated_at).toLocaleDateString() !== today)
  return [{ label: '今天', items: recent }, { label: '更早的对话', items: older }].filter((group) => group.items.length)
}

function readDataUrl(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result))
    reader.onerror = () => reject(new Error('图片读取失败，请重新选择。'))
    reader.readAsDataURL(file)
  })
}

function flushPendingTokens(core: SessionCore, rt: StreamRuntime) {
  clearTimeout(rt.renderTimer)
  rt.renderTimer = undefined
  const assistant = core.messages.value.find((item) => item.id === rt.pendingAssistantId)
  if (assistant) assistant.content += rt.pendingText
  rt.pendingText = ''
}

async function ensureConversationId(core: SessionCore, deps: ChatSessionDeps): Promise<string> {
  if (core.selected.value) return core.selected.value
  const created = await api<Conversation>('/conversations', {
    method: 'POST',
    body: JSON.stringify({ provider: deps.provider.value }),
  })
  core.selected.value = created.id
  core.conversations.value.unshift(created)
  localStorage.setItem('qwen-conversation', created.id)
  return created.id
}

function applyStreamEvent(
  core: SessionCore,
  deps: ChatSessionDeps,
  rt: StreamRuntime,
  id: string,
  event: SseEvent,
  tracker: { assistantId: string; receivedMeta: boolean },
) {
  if (event.name === 'meta') {
    tracker.receivedMeta = true
    tracker.assistantId = event.data.assistant_id
    if (core.selected.value === id) core.messages.value = event.data.conversation.messages || []
    const item = core.conversations.value.find((entry) => entry.id === id)
    if (item) {
      item.title = event.data.conversation.title
      item.updated_at = event.data.conversation.updated_at
    }
    deps.onScrollBottom(true)
  } else if (event.name === 'token' && core.selected.value === id) {
    rt.pendingAssistantId = tracker.assistantId
    rt.pendingText += event.data.delta
    if (!rt.renderTimer) {
      rt.renderTimer = setTimeout(() => { flushPendingTokens(core, rt); deps.onScrollBottom() }, 120)
    }
  } else if (event.name === 'done' || event.name === 'error') {
    flushPendingTokens(core, rt)
    const index = core.messages.value.findIndex((item) => item.id === tracker.assistantId)
    if (core.selected.value === id && index >= 0) core.messages.value[index] = event.data.message
    if (event.data.detail) core.notify(event.data.detail)
    deps.onScrollBottom()
  }
}

async function finalizeStream(core: SessionCore, deps: ChatSessionDeps, rt: StreamRuntime, id: string | null) {
  flushPendingTokens(core, rt)
  if (id && core.selected.value === id) {
    try {
      const restored = await api<Conversation>(`/conversations/${id}`)
      if (core.selected.value === id) core.messages.value = restored.messages || []
    } catch (error) {
      console.warn('Failed to reload conversation after stream:', error)
    }
  }
  core.generating.value = false
  rt.streamId = null
  core.controller.value = null
  try {
    await core.refreshList()
  } catch (error) {
    console.warn('Failed to refresh conversation list after stream:', error)
  }
  deps.onScrollBottom()
  deps.onFocusInput()
}

async function runSend(core: SessionCore, deps: ChatSessionDeps, rt: StreamRuntime) {
  if (!core.canSend.value) return
  const content = core.draft.value.trim()
  const image = core.attachment.value
  core.generating.value = true
  const abort = new AbortController()
  core.controller.value = abort
  let id = core.selected.value
  const tracker = { assistantId: '', receivedMeta: false }
  try {
    id = await ensureConversationId(core, deps)
    rt.streamId = id
    core.draft.value = ''
    core.attachment.value = null
    deps.onResizeInput()
    await streamMessage(
      id,
      { content, image: image?.data || null, max_tokens: deps.maxTokens.value },
      abort.signal,
      (event) => applyStreamEvent(core, deps, rt, id!, event, tracker),
    )
  } catch (error) {
    if ((error as Error).name !== 'AbortError') core.notify((error as Error).message)
    if (!tracker.receivedMeta) {
      core.draft.value = content
      core.attachment.value = image
      deps.onResizeInput()
    }
  } finally {
    await finalizeStream(core, deps, rt, id)
  }
}

async function stopActiveStream(core: SessionCore, rt: StreamRuntime) {
  const id = rt.streamId
  if (!id) return
  try {
    await api(`/conversations/${id}/stop`, { method: 'POST' })
  } catch (error) {
    console.warn('Stop request failed; aborting stream locally:', error)
  }
  core.controller.value?.abort()
}

async function runSelectConversation(
  core: SessionCore,
  deps: ChatSessionDeps,
  rt: StreamRuntime,
  counter: { value: number },
  id: string,
) {
  if (id === core.selected.value) return
  const attempt = ++counter.value
  if (core.generating.value) await stopActiveStream(core, rt)
  core.loading.value = true
  try {
    const data = await api<Conversation>(`/conversations/${id}`)
    if (attempt !== counter.value) return
    core.selected.value = id
    core.messages.value = data.messages || []
    if (deps.provider.value !== data.provider) {
      deps.switchProviderState(data.provider)
      await deps.refreshStatus()
    }
    localStorage.setItem('qwen-conversation', id)
    deps.onCloseMobileSidebar?.()
    deps.onScrollBottom(true)
  } catch (error) {
    core.notify((error as Error).message)
  } finally {
    if (attempt === counter.value) core.loading.value = false
  }
}

async function runNewChat(core: SessionCore, deps: ChatSessionDeps, rt: StreamRuntime, counter: { value: number }) {
  ++counter.value
  if (core.generating.value) await stopActiveStream(core, rt)
  core.loading.value = false
  core.selected.value = null
  core.messages.value = []
  core.draft.value = ''
  core.attachment.value = null
  localStorage.removeItem('qwen-conversation')
  deps.onCloseMobileSidebar?.()
  deps.onResizeInput()
  deps.onFocusInput()
}

async function runAttachFile(core: SessionCore, deps: ChatSessionDeps, file: File) {
  if (!['image/png', 'image/jpeg', 'image/webp'].includes(file.type)) {
    core.notify('请选择 PNG、JPEG 或 WebP 图片。')
    return
  }
  if (file.size > 6 * 1024 * 1024) {
    core.notify('图片请控制在 6MB 以内。')
    return
  }
  try {
    core.attachment.value = { name: file.name, data: await readDataUrl(file) }
    deps.onFocusInput()
  } catch (error) {
    core.notify((error as Error).message)
  }
}

async function runCopyMessage(core: SessionCore, message: Message) {
  try {
    await navigator.clipboard.writeText(message.content)
    core.copied.value = message.id
    setTimeout(() => { core.copied.value = '' }, 1800)
  } catch (error) {
    console.warn('Clipboard copy failed:', error)
    core.notify('复制失败，请手动选择文本。')
  }
}

function runExportChat(core: SessionCore) {
  if (!core.messages.value.length) return
  const title = core.current.value?.title || '对话'
  const text = buildExportMarkdown(title, core.messages.value)
  const url = URL.createObjectURL(new Blob([text], { type: 'text/markdown;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = `${title.replace(/[<>:"/\\|?*]/g, '_')}.md`
  link.click()
  URL.revokeObjectURL(url)
}

async function runConfirmDialog(
  core: SessionCore,
  deps: ChatSessionDeps,
  rt: StreamRuntime,
  counter: { value: number },
) {
  if (!core.selected.value) return
  try {
    if (core.dialog.value === 'rename') {
      if (!core.renameTitle.value.trim()) return
      await api(`/conversations/${core.selected.value}`, {
        method: 'PATCH',
        body: JSON.stringify({ title: core.renameTitle.value.trim() }),
      })
    } else {
      if (core.generating.value) await stopActiveStream(core, rt)
      await api(`/conversations/${core.selected.value}`, { method: 'DELETE' })
      await runNewChat(core, deps, rt, counter)
      core.notify('对话已删除。')
    }
    core.dialog.value = null
    await core.refreshList()
  } catch (error) {
    core.notify((error as Error).message)
  }
}

function createCoreState(deps: ChatSessionDeps) {
  const conversations = ref<Conversation[]>([])
  const selected = ref<string | null>(null)
  const messages = ref<Message[]>([])
  const draft = ref('')
  const search = ref('')
  const generating = ref(false)
  const loading = ref(false)
  const dialog = ref<'rename' | 'delete' | null>(null)
  const renameTitle = ref('')
  const toast = ref('')
  const copied = ref('')
  const attachment = ref<ChatAttachment | null>(null)
  const controller = ref<AbortController | null>(null)
  let toastTimer: ReturnType<typeof setTimeout> | undefined

  const current = computed(() => conversations.value.find((item) => item.id === selected.value))
  const filtered = computed(() =>
    conversations.value.filter((item) => `${item.title} ${item.preview || ''}`.toLowerCase().includes(search.value.toLowerCase())),
  )
  const groups = computed(() => groupConversations(filtered.value))
  const canSend = computed(
    () =>
      !!(draft.value.trim() || attachment.value) &&
      !!deps.model.value?.ready &&
      (!attachment.value || deps.model.value.image_input) &&
      !loading.value &&
      !generating.value,
  )
  const notify = (text: string) => {
    toast.value = text
    clearTimeout(toastTimer)
    toastTimer = setTimeout(() => { toast.value = '' }, 4200)
  }
  const refreshList = async () => { conversations.value = await api<Conversation[]>('/conversations') }
  const clearToast = () => clearTimeout(toastTimer)

  return {
    core: {
      conversations, selected, messages, draft, search, generating, loading, dialog, renameTitle,
      toast, copied, attachment, controller, current, canSend, notify, refreshList,
    } as SessionCore,
    filtered,
    groups,
    clearToast,
  }
}

export function useChatSession(deps: ChatSessionDeps) {
  const { core, filtered, groups, clearToast } = createCoreState(deps)
  const rt: StreamRuntime = { streamId: null, renderTimer: undefined, pendingText: '', pendingAssistantId: '' }
  const counter = { value: 0 }

  const chooseProvider = async (next: Provider) => {
    const text = core.draft.value
    const image = core.attachment.value
    await runNewChat(core, deps, rt, counter)
    deps.switchProviderState(next)
    core.draft.value = text
    core.attachment.value = image
    await deps.refreshStatus()
    deps.onResizeInput()
  }

  return {
    ...core,
    filtered,
    groups,
    flushTokens: () => flushPendingTokens(core, rt),
    stopGeneration: () => stopActiveStream(core, rt),
    send: () => runSend(core, deps, rt),
    selectConversation: (id: string) => runSelectConversation(core, deps, rt, counter, id),
    newChat: () => runNewChat(core, deps, rt, counter),
    chooseProvider,
    attachFile: (file: File) => runAttachFile(core, deps, file),
    copyMessage: (msg: Message) => runCopyMessage(core, msg),
    exportChat: () => runExportChat(core),
    openDialog: (type: 'rename' | 'delete') => {
      core.dialog.value = type
      core.renameTitle.value = core.current.value?.title || ''
    },
    confirmDialog: () => runConfirmDialog(core, deps, rt, counter),
    cleanup: () => {
      clearToast()
      clearTimeout(rt.renderTimer)
      core.controller.value?.abort()
    },
  }
}
