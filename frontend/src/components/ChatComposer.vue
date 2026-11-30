<script setup lang="ts">
import { nextTick, ref } from 'vue'
import {
  X, Send, Square, ImagePlus, Cpu, ChevronDown,
  RefreshCw, CircleAlert, ArrowDown, Cloud,
} from '@lucide/vue'
import type { ModelStatus, Provider } from '../api'
import type { ChatAttachment } from '../composables/useChatSession'
import { firstImageFromTransfer } from '../attachments'

const props = defineProps<{
  draft: string
  attachment: ChatAttachment | null
  generating: boolean
  canSend: boolean
  nearBottom: boolean
  hasMessages: boolean
  provider: Provider
  model: ModelStatus | null
  modelName: string
}>()

const emit = defineEmits<{
  'update:draft': [value: string]
  send: []
  stop: []
  'scroll-bottom': []
  'open-model': []
  'refresh-status': []
  'pick-image': []
  'remove-attachment': []
  'attach-file': [file: File]
}>()

const textarea = ref<HTMLTextAreaElement>()
const dragging = ref(false)

function resize() {
  nextTick(() => {
    if (textarea.value) {
      textarea.value.style.height = 'auto'
      textarea.value.style.height = `${Math.min(textarea.value.scrollHeight, 180)}px`
    }
  })
}

function focus() {
  nextTick(() => textarea.value?.focus())
}

function onInput(event: Event) {
  emit('update:draft', (event.target as HTMLTextAreaElement).value)
  resize()
}

function onKey(event: KeyboardEvent) {
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
    event.preventDefault()
    if (props.canSend) emit('send')
  }
}

function onPaste(event: ClipboardEvent) {
  const file = firstImageFromTransfer(event.clipboardData)
  if (!file) return
  event.preventDefault()
  emit('attach-file', file)
}

function onDragOver(event: DragEvent) {
  if (event.dataTransfer?.types?.includes('Files')) {
    event.preventDefault()
    dragging.value = true
  }
}

function onDragLeave(event: DragEvent) {
  if (event.currentTarget === event.target) dragging.value = false
}

function onDrop(event: DragEvent) {
  dragging.value = false
  const file = firstImageFromTransfer(event.dataTransfer)
  if (!file) return
  event.preventDefault()
  emit('attach-file', file)
}

defineExpose({ resize, focus })
</script>

<template>
  <div class="composer-area" :class="{ 'has-messages': hasMessages }">
    <button v-if="!nearBottom && hasMessages" class="scroll-bottom" aria-label="滚动到最新消息" @click="emit('scroll-bottom')">
      <ArrowDown :size="17" />
    </button>
    <div v-if="model && !model.ready" class="offline-banner">
      <CircleAlert :size="16" />
      <span>{{ provider === 'cloud' ? '云端尚未配置完成，请先设置连接。' : '模型暂未连接，可以先写下你的问题。' }}</span>
      <button @click="provider === 'cloud' ? emit('open-model') : emit('refresh-status')">
        <RefreshCw :size="14" />{{ provider === 'cloud' ? '配置连接' : '重新连接' }}
      </button>
    </div>
    <p v-if="provider === 'cloud'" class="cloud-chat-notice">发送后，当前问题及此会话历史会交给配置的云端服务处理。</p>
    <p v-if="attachment && !model?.image_input" class="provider-error">此模型未配置识图能力，请移除图片或切换模型。</p>
    <div
      class="composer"
      :class="{ busy: generating, dragging }"
      @dragover="onDragOver"
      @dragleave="onDragLeave"
      @drop="onDrop"
    >
      <div v-if="attachment" class="attachment-preview">
        <img :src="attachment.data" alt="待发送图片预览" />
        <div><strong>{{ attachment.name }}</strong><span>图片已准备好</span></div>
        <button class="icon-button" aria-label="移除图片" @click="emit('remove-attachment')"><X :size="16" /></button>
      </div>
      <textarea
        ref="textarea"
        :value="draft"
        aria-label="输入问题"
        placeholder="有什么想一起弄明白的？支持粘贴或拖拽图片…"
        rows="1"
        maxlength="20000"
        @input="onInput"
        @keydown="onKey"
        @paste="onPaste"
      ></textarea>
      <div class="composer-toolbar">
        <div class="composer-tools">
          <button
            class="icon-button attach-button"
            aria-label="添加图片"
            title="添加图片（PNG / JPEG / WebP，最大 6MB）"
            :disabled="generating || !model?.image_input"
            @click="emit('pick-image')"
          ><ImagePlus :size="20" /></button>
          <span class="composer-tool-divider"></span>
          <button class="model-chip" @click="emit('open-model')">
            <Cloud v-if="provider === 'cloud'" :size="14" /><Cpu v-else :size="14" />
            <span>{{ modelName }}</span>
            <ChevronDown :size="13" />
          </button>
        </div>
        <div class="send-tools">
          <span class="keyboard-hint">Enter 发送</span>
          <button v-if="generating" class="send-button stop-button" aria-label="停止生成" title="停止生成" @click="emit('stop')">
            <Square :size="17" fill="currentColor" />
          </button>
          <button v-else class="send-button" aria-label="发送消息" title="发送消息" :disabled="!canSend" @click="emit('send')">
            <Send :size="18" />
          </button>
        </div>
      </div>
    </div>
    <div class="composer-caption"><span>内容由 AI 生成，请核实重要信息。</span><span>Shift + Enter 换行</span></div>
  </div>
</template>
