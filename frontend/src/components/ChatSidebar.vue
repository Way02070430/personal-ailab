<script setup lang="ts">
import { nextTick, ref } from 'vue'
import { Plus, Search, MessageSquare, X, Cpu, ChevronDown, Cloud } from '@lucide/vue'
import type { Conversation, ModelStatus, Provider, User } from '../api'
import type { ThemePreference } from '../theme'
import BrandMark from './BrandMark.vue'
import IcpFooter from './IcpFooter.vue'
import UserMenu from './UserMenu.vue'

defineProps<{
  open: boolean
  user: User
  conversations: Conversation[]
  groups: Array<{ label: string; items: Conversation[] }>
  selected: string | null
  search: string
  provider: Provider
  model: ModelStatus | null
  modelName: string
  statusText: string
  theme: ThemePreference
}>()

const emit = defineEmits<{
  close: []
  'new-chat': []
  select: [id: string]
  'update:search': [value: string]
  'open-model': []
  'open-accounts': []
  password: []
  logout: []
  'update:theme': [value: ThemePreference]
  'open-shortcuts': []
}>()

const searchInput = ref<HTMLInputElement>()

function focusSearch() {
  nextTick(() => searchInput.value?.focus())
}

defineExpose({ focusSearch })
</script>

<template>
  <button v-if="open" class="mobile-scrim" aria-label="收起侧边栏" @click="emit('close')"></button>
  <aside class="sidebar" :class="{ open }">
    <div class="brand">
      <BrandMark size="md" />
    </div>
    <button class="new-chat" @click="emit('new-chat')"><Plus :size="18" />新建对话<kbd>＋</kbd></button>
    <label class="search-box">
      <Search :size="16" />
      <input
        ref="searchInput"
        :value="search"
        aria-label="搜索历史对话"
        placeholder="搜索对话"
        @input="emit('update:search', ($event.target as HTMLInputElement).value)"
      />
      <span v-if="search" class="clear-search" @click="emit('update:search', '')"><X :size="14" /></span>
    </label>
    <div class="history-scroll">
      <div class="history-heading">我的对话 <span>{{ conversations.length }}</span></div>
      <template v-if="groups.length">
        <section v-for="group in groups" :key="group.label" class="history-group">
          <h2>{{ group.label }}</h2>
          <button
            v-for="item in group.items"
            :key="item.id"
            class="conversation-item"
            :class="{ selected: selected === item.id }"
            :title="item.title"
            @click="emit('select', item.id)"
          >
            <MessageSquare :size="16" />
            <span>{{ item.title }}</span>
            <span v-if="selected === item.id" class="selected-mark"></span>
          </button>
        </section>
      </template>
      <div v-else class="history-empty">
        <MessageSquare :size="24" />
        <p>{{ search ? '没有找到相关对话' : '想法从这里积累' }}</p>
        <span>{{ search ? '换个关键词试试' : '开始聊天后，记录会保存在这里' }}</span>
      </div>
    </div>
    <button class="sidebar-model" @click="emit('open-model')">
      <span class="model-mini"><Cloud v-if="provider === 'cloud'" :size="18" /><Cpu v-else :size="18" /></span>
      <span class="sidebar-model-text">
        <strong>{{ modelName }}</strong>
        <small><i :class="{ offline: !model?.ready }"></i>{{ statusText }}</small>
      </span>
      <ChevronDown :size="15" />
    </button>
    <UserMenu
      :user="user"
      :theme="theme"
      @open-accounts="emit('open-accounts')"
      @open-shortcuts="emit('open-shortcuts')"
      @password="emit('password')"
      @logout="emit('logout')"
      @update:theme="emit('update:theme', $event)"
    />
    <IcpFooter variant="sidebar" />
  </aside>
</template>
