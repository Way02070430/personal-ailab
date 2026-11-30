<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { PanelLeft, MoreHorizontal, Pencil, Trash2, Download, CircleAlert } from '@lucide/vue'
import type { Conversation, User } from './api'
import { isMacPlatform, shortcutList } from './shortcuts'
import { useModelStatus } from './composables/useModelStatus'
import { useChatSession } from './composables/useChatSession'
import { useTheme } from './composables/useTheme'
import { useShortcuts } from './composables/useShortcuts'
import ChatSidebar from './components/ChatSidebar.vue'
import ChatMessageList from './components/ChatMessageList.vue'
import ChatComposer from './components/ChatComposer.vue'
import ModalShell from './components/ModalShell.vue'
import ShortcutHelp from './components/ShortcutHelp.vue'
import ProviderSettings from './ProviderSettings.vue'
import AccountManager from './AccountManager.vue'

defineProps<{ user: User }>()
const emit = defineEmits<{ logout: []; password: [] }>()

const sidebarOpen = ref(window.innerWidth > 760)
const infoOpen = ref(false)
const accountsOpen = ref(false)
const shortcutsOpen = ref(false)
const menuOpen = ref(false)
const nearBottom = ref(true)
const scroller = ref<HTMLElement>()
const fileInput = ref<HTMLInputElement>()
const sidebar = ref<InstanceType<typeof ChatSidebar>>()
const composer = ref<InstanceType<typeof ChatComposer>>()
let statusTimer: ReturnType<typeof setInterval> | undefined

const themeState = useTheme()
const shortcutItems = computed(() => shortcutList(isMacPlatform()))
const currentConversation = ref<Conversation | undefined>(undefined)
const status = useModelStatus(currentConversation)

function scrollBottom(force = false) {
  nextTick(() => {
    if (scroller.value && (nearBottom.value || force)) {
      scroller.value.scrollTop = scroller.value.scrollHeight
    }
  })
}

function onScroll() {
  if (scroller.value) {
    nearBottom.value = scroller.value.scrollHeight - scroller.value.scrollTop - scroller.value.clientHeight < 160
  }
}

const session = useChatSession({
  provider: status.provider,
  model: status.model,
  maxTokens: status.maxTokens,
  refreshStatus: status.refreshStatus,
  switchProviderState: status.switchProviderState,
  onScrollBottom: (force) => {
    if (force) nearBottom.value = true
    scrollBottom(force)
  },
  onResizeInput: () => composer.value?.resize(),
  onFocusInput: () => composer.value?.focus(),
  onCloseMobileSidebar: () => {
    menuOpen.value = false
    if (window.innerWidth <= 760) sidebarOpen.value = false
  },
})

watch(session.current, (value) => {
  currentConversation.value = value
}, { immediate: true })

async function chooseImage(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (file) await session.attachFile(file)
}

function fillPrompt(kind: string) {
  const prompts: Record<string, string> = {
    code: '请帮我逐步解释下面这段代码的思路和关键调用：\n\n',
    concept: '请用直观的例子解释 KV cache 的原理、收益和显存开销。',
    debug: '请帮我分析这个报错，并给出逐步排查的方法：\n\n',
  }
  if (kind === 'image') fileInput.value?.click()
  else {
    session.draft.value = prompts[kind] || ''
    composer.value?.resize()
    composer.value?.focus()
  }
}

function openDialog(type: 'rename' | 'delete') {
  session.openDialog(type)
  menuOpen.value = false
}

function handleExport() {
  session.exportChat()
  menuOpen.value = false
}

async function handleChooseProvider(next: 'local' | 'cloud') {
  infoOpen.value = false
  await session.chooseProvider(next)
}

function closeOverlays() {
  infoOpen.value = false
  accountsOpen.value = false
  shortcutsOpen.value = false
  session.dialog.value = null
  menuOpen.value = false
  if (window.innerWidth <= 760) sidebarOpen.value = false
}

function focusSearch() {
  if (!sidebarOpen.value) sidebarOpen.value = true
  sidebar.value?.focusSearch()
}

useShortcuts({
  'focus-search': focusSearch,
  'new-chat': () => { void session.newChat() },
  'toggle-help': () => { shortcutsOpen.value = !shortcutsOpen.value },
  escape: closeOverlays,
})

function syncDrawerScrollLock() {
  document.body.style.overflow = sidebarOpen.value && window.innerWidth <= 760 ? 'hidden' : ''
}

function preventWindowFileDrop(event: DragEvent) {
  if (event.dataTransfer?.types?.includes('Files')) {
    event.preventDefault()
  }
}

watch(sidebarOpen, syncDrawerScrollLock)

onMounted(async () => {
  window.addEventListener('resize', syncDrawerScrollLock)
  window.addEventListener('dragover', preventWindowFileDrop)
  window.addEventListener('drop', preventWindowFileDrop)
  await Promise.allSettled([session.refreshList(), status.refreshStatus()])
  const previous = localStorage.getItem('qwen-conversation')
  if (previous && session.conversations.value.some((item) => item.id === previous)) {
    await session.selectConversation(previous)
  }
  statusTimer = setInterval(status.refreshStatus, 30000)
})

onBeforeUnmount(() => {
  clearInterval(statusTimer)
  window.removeEventListener('resize', syncDrawerScrollLock)
  window.removeEventListener('dragover', preventWindowFileDrop)
  window.removeEventListener('drop', preventWindowFileDrop)
  document.body.style.overflow = ''
  session.cleanup()
})
</script>

<template>
  <div class="workspace" :class="{ 'sidebar-hidden': !sidebarOpen }">
    <ChatSidebar
      ref="sidebar"
      :open="sidebarOpen"
      :user="user"
      :conversations="session.conversations.value"
      :groups="session.groups.value"
      :selected="session.selected.value"
      :search="session.search.value"
      :provider="status.provider.value"
      :model="status.model.value"
      :model-name="status.modelName.value"
      :status-text="status.statusText.value"
      :theme="themeState.preference.value"
      @close="sidebarOpen = false"
      @new-chat="session.newChat"
      @select="session.selectConversation"
      @update:search="session.search.value = $event"
      @open-model="infoOpen = true"
      @open-accounts="accountsOpen = true"
      @open-shortcuts="shortcutsOpen = true"
      @update:theme="themeState.setPreference"
      @password="emit('password')"
      @logout="emit('logout')"
    />

    <main class="main-panel">
      <header class="topbar">
        <div class="topbar-left">
          <button
            class="icon-button sidebar-toggle"
            :aria-label="sidebarOpen ? '收起侧边栏' : '展开侧边栏'"
            @click="sidebarOpen = !sidebarOpen"
          ><PanelLeft :size="19" /></button>
          <span class="topbar-divider"></span>
          <span class="page-title">{{ session.current.value?.title || '新的对话' }}</span>
        </div>
        <div class="topbar-right">
          <span class="connection-tag" :class="{ offline: !status.model.value?.ready }">
            <i></i>{{ status.provider.value === 'cloud' ? '云端模式' : status.model.value?.online ? '本地运行' : '等待连接' }}
          </span>
          <div v-if="session.selected.value" class="conversation-menu">
            <button class="icon-button" aria-label="对话操作" :aria-expanded="menuOpen" @click="menuOpen = !menuOpen">
              <MoreHorizontal :size="20" />
            </button>
            <div v-if="menuOpen" class="dropdown-menu">
              <button @click="openDialog('rename')"><Pencil :size="15" />重命名</button>
              <button :disabled="!session.messages.value.length" @click="handleExport"><Download :size="15" />导出 Markdown</button>
              <button class="danger" @click="openDialog('delete')"><Trash2 :size="15" />删除对话</button>
            </div>
          </div>
        </div>
      </header>

      <section ref="scroller" class="chat-scroll" @scroll="onScroll">
        <ChatMessageList
          :loading="session.loading.value"
          :messages="session.messages.value"
          :provider="status.provider.value"
          :model="status.model.value"
          :model-name="status.modelName.value"
          :copied="session.copied.value"
          @fill-prompt="fillPrompt"
          @copy="session.copyMessage"
          @notify="session.notify"
        />
      </section>

      <ChatComposer
        ref="composer"
        :draft="session.draft.value"
        :attachment="session.attachment.value"
        :generating="session.generating.value"
        :can-send="session.canSend.value"
        :near-bottom="nearBottom"
        :has-messages="!!session.messages.value.length"
        :provider="status.provider.value"
        :model="status.model.value"
        :model-name="status.modelName.value"
        @update:draft="session.draft.value = $event"
        @send="session.send"
        @stop="session.stopGeneration"
        @scroll-bottom="scrollBottom(true)"
        @open-model="infoOpen = true"
        @refresh-status="status.refreshStatus"
        @pick-image="fileInput?.click()"
        @remove-attachment="session.attachment.value = null"
        @attach-file="session.attachFile"
      />
      <input ref="fileInput" type="file" accept="image/png,image/jpeg,image/webp" hidden @change="chooseImage" />
    </main>

    <Transition name="toast">
      <div v-if="session.toast.value" class="toast-message" role="status">
        <CircleAlert :size="17" />{{ session.toast.value }}
      </div>
    </Transition>

    <ProviderSettings
      v-if="infoOpen"
      :provider="status.provider.value"
      :output-limit="status.maxTokens.value"
      :admin="user.role === 'admin'"
      @close="infoOpen = false"
      @choose="handleChooseProvider"
      @limit="status.setLimit"
      @updated="status.refreshStatus"
    />
    <AccountManager v-if="accountsOpen" @close="accountsOpen = false" />
    <ShortcutHelp v-if="shortcutsOpen" :items="shortcutItems" @close="shortcutsOpen = false" />

    <ModalShell
      v-if="session.dialog.value"
      :title="session.dialog.value === 'rename' ? '重命名对话' : '删除这段对话？'"
      labelledby="confirm-title"
      size="sm"
      @close="session.dialog.value = null"
    >
      <input
        v-if="session.dialog.value === 'rename'"
        v-model="session.renameTitle.value"
        class="dialog-input"
        aria-label="对话标题"
        maxlength="80"
        @keydown.enter="session.confirmDialog"
      />
      <p v-else>这段对话及其中的图片会从平台删除，无法恢复。</p>
      <template #footer>
        <div class="dialog-actions">
          <button class="provider-secondary" @click="session.dialog.value = null">取消</button>
          <button
            class="provider-primary"
            :class="{ destructive: session.dialog.value === 'delete' }"
            @click="session.confirmDialog"
          >
            {{ session.dialog.value === 'rename' ? '保存' : '删除对话' }}
          </button>
        </div>
      </template>
    </ModalShell>
  </div>
</template>
