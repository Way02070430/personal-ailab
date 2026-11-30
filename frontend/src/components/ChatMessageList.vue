<script setup lang="ts">
import {
  Plus, Copy, Check, Code2, BookOpen, Terminal,
  LoaderCircle, CircleAlert, Image as ImageIcon,
} from '@lucide/vue'
import { BRAND_EYEBROW } from '../brand'
import { highlighterReady, renderMarkdown } from '../markdown'
import type { Message, ModelStatus, Provider } from '../api'
import BrandMark from './BrandMark.vue'

defineProps<{
  loading: boolean
  messages: Message[]
  provider: Provider
  model: ModelStatus | null
  modelName: string
  copied: string
}>()

const emit = defineEmits<{
  'fill-prompt': [kind: string]
  copy: [message: Message]
  notify: [text: string]
}>()

function renderMessage(message: Message): string {
  // Touch reactive ref so completed code blocks re-render once the lazy highlighter chunk loads.
  void highlighterReady.value
  return renderMarkdown(message.content, { highlight: message.status !== 'streaming' })
}

async function onMarkdownClick(event: MouseEvent) {
  const target = event.target as HTMLElement | null
  const button = target?.closest<HTMLButtonElement>('[data-code-copy]')
  if (!button) return
  const code = button.closest('.code-block')?.querySelector('code')?.textContent || ''
  try {
    await navigator.clipboard.writeText(code)
    button.textContent = '已复制'
    setTimeout(() => { button.textContent = '复制' }, 1800)
  } catch (error) {
    console.warn('Code block copy failed:', error)
    emit('notify', '复制代码失败，请手动选择复制。')
  }
}
</script>

<template>
  <div v-if="loading" class="loading-state">
    <LoaderCircle class="spin" :size="24" />
    <span>正在读取对话</span>
  </div>
  <div v-else-if="!messages.length" class="welcome">
    <div class="welcome-eyebrow"><span class="eyebrow-line"></span>{{ BRAND_EYEBROW }}</div>
    <div class="welcome-mark">
      <BrandMark size="lg" :with-text="false" />
    </div>
    <h1>从一个问题开始。</h1>
    <p class="welcome-intro">和 AI 一起读代码、理清概念、解决问题。</p>
    <div class="starter-cards">
      <button class="starter-card" @click="emit('fill-prompt', 'code')">
        <span class="starter-icon blue"><Code2 :size="21" /></span>
        <strong>读懂一段代码</strong>
        <span>拆解思路与关键调用</span>
        <Plus :size="16" class="starter-plus" />
      </button>
      <button class="starter-card" @click="emit('fill-prompt', 'concept')">
        <span class="starter-icon green"><BookOpen :size="21" /></span>
        <strong>解释一个概念</strong>
        <span>从例子出发，理解原理</span>
        <Plus :size="16" class="starter-plus" />
      </button>
      <button class="starter-card" @click="emit('fill-prompt', 'debug')">
        <span class="starter-icon amber"><Terminal :size="21" /></span>
        <strong>一起定位报错</strong>
        <span>整理线索，逐步排查</span>
        <Plus :size="16" class="starter-plus" />
      </button>
      <button class="starter-card" @click="emit('fill-prompt', 'image')">
        <span class="starter-icon violet"><ImageIcon :size="21" /></span>
        <strong>看图提问</strong>
        <span>上传截图或技术示意图</span>
        <Plus :size="16" class="starter-plus" />
      </button>
    </div>
    <div class="welcome-capabilities">
      <span>{{ provider === 'local' ? '9B 参数' : '云端 API' }}</span>
      <b>·</b>
      <span>{{ ((model?.context_size || 32768) / 1024).toFixed(0) }}K 上下文</span>
      <b>·</b>
      <span>{{ model?.image_input ? '文字与图片' : '文字输入' }}</span>
    </div>
  </div>
  <div v-else class="message-list" @click="onMarkdownClick">
    <div class="conversation-start">
      <span></span>{{ provider === 'cloud' ? '云端推理 · 记录保存在当前平台' : '对话保存在当前平台' }}<span></span>
    </div>
    <article v-for="message in messages" :key="message.id" class="message" :class="message.role">
      <template v-if="message.role === 'user'">
        <div class="user-content">
          <img v-if="message.image_url" :src="message.image_url" class="message-image" alt="本轮上传的图片" />
          <p v-if="message.content">{{ message.content }}</p>
          <span v-else class="image-label">图片提问</span>
        </div>
        <span class="user-avatar">我</span>
      </template>
      <template v-else>
        <span class="assistant-avatar"><BrandMark size="sm" :with-text="false" /></span>
        <div class="assistant-content">
          <div class="assistant-heading">
            <strong>{{ message.metrics?.response_source === 'runtime' ? '平台' : message.metrics?.model_name || (provider === 'cloud' ? modelName : 'Qwen3.5-9B') }}</strong>
            <span>{{ message.metrics?.response_source === 'runtime' ? '运行状态说明' : (message.metrics?.provider || provider) === 'cloud' ? '云端模型' : '本地模型' }}</span>
            <span v-if="message.status === 'streaming'" class="generating-label"><i></i>正在生成</span>
          </div>
          <div
            v-if="message.content"
            class="markdown"
            :class="{ streaming: message.status === 'streaming' }"
            v-html="renderMessage(message)"
          ></div>
          <div v-else-if="message.status === 'streaming'" class="thinking-dots" aria-label="正在等待回答"><i></i><i></i><i></i></div>
          <p v-if="message.status === 'error'" class="message-error"><CircleAlert :size="16" />{{ message.error || '生成失败，请重试。' }}</p>
          <div v-if="message.status !== 'streaming'" class="message-footer">
            <button v-if="message.content" class="copy-button" :aria-label="copied === message.id ? '已复制' : '复制回答'" @click="emit('copy', message)">
              <Check v-if="copied === message.id" :size="15" />
              <Copy v-else :size="15" />
            </button>
            <span v-if="message.status === 'stopped'" class="stopped-label">已停止生成</span>
            <span v-if="message.metrics?.finish_reason === 'length'" class="stopped-label">已达输出上限，可继续提问</span>
            <template v-if="message.metrics?.tokens_per_second">
              <span>{{ message.metrics.tokens_per_second.toFixed(1) }} token/s</span>
              <span class="metric-separator">·</span>
              <span>{{ message.metrics.output_tokens }} tokens</span>
            </template>
            <span v-else-if="message.metrics?.output_tokens != null">输出 {{ message.metrics.output_tokens }} tokens</span>
            <span v-if="message.metrics?.provider === 'cloud' && message.metrics.input_tokens != null">输入 {{ message.metrics.input_tokens }} tokens</span>
            <span v-if="message.metrics?.first_token_ms && message.status === 'completed'" class="first-token">首字 {{ (message.metrics.first_token_ms / 1000).toFixed(2) }}s</span>
          </div>
        </div>
      </template>
    </article>
  </div>
</template>
