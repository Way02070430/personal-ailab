<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { ChevronUp, KeyRound, Keyboard, LogOut, Users } from '@lucide/vue'
import type { User } from '../api'
import type { ThemePreference } from '../theme'
import ThemeSwitch from './ThemeSwitch.vue'

defineProps<{
  user: User
  theme: ThemePreference
}>()

const emit = defineEmits<{
  'open-accounts': []
  password: []
  logout: []
  'update:theme': [value: ThemePreference]
  'open-shortcuts': []
}>()

const open = ref(false)
const root = ref<HTMLElement>()

function close() {
  open.value = false
}

function handleAction(action: 'open-accounts' | 'password' | 'logout' | 'open-shortcuts') {
  close()
  if (action === 'open-accounts') emit('open-accounts')
  else if (action === 'password') emit('password')
  else if (action === 'logout') emit('logout')
  else emit('open-shortcuts')
}

function onDocumentClick(event: MouseEvent) {
  if (open.value && root.value && !root.value.contains(event.target as Node)) close()
}

function onKeydown(event: KeyboardEvent) {
  if (open.value && event.key === 'Escape') close()
}

onMounted(() => {
  document.addEventListener('click', onDocumentClick)
  document.addEventListener('keydown', onKeydown)
})

onBeforeUnmount(() => {
  document.removeEventListener('click', onDocumentClick)
  document.removeEventListener('keydown', onKeydown)
})
</script>

<template>
  <div ref="root" class="user-menu">
    <div v-if="open" class="user-popover" role="menu" aria-label="账号与界面设置">
      <div class="user-popover-section">
        <span class="user-popover-label">外观主题</span>
        <ThemeSwitch :model-value="theme" @update:model-value="emit('update:theme', $event)" />
      </div>
      <div class="user-popover-divider"></div>
      <button v-if="user.role === 'admin'" type="button" role="menuitem" @click="handleAction('open-accounts')">
        <Users :size="15" />账号管理
      </button>
      <button type="button" role="menuitem" @click="handleAction('open-shortcuts')">
        <Keyboard :size="15" />键盘快捷键
      </button>
      <button type="button" role="menuitem" @click="handleAction('password')">
        <KeyRound :size="15" />修改密码
      </button>
      <div class="user-popover-divider"></div>
      <button type="button" role="menuitem" class="danger" @click="handleAction('logout')">
        <LogOut :size="15" />退出登录
      </button>
    </div>

    <button
      type="button"
      class="user-menu-trigger"
      :aria-expanded="open"
      aria-haspopup="menu"
      aria-label="打开账号菜单"
      @click="open = !open"
    >
      <span class="profile-avatar">{{ user.username[0]?.toUpperCase() }}</span>
      <span class="user-menu-meta">
        <strong>{{ user.username }}</strong>
        <small>{{ user.role === 'admin' ? '管理员' : '同学' }}</small>
      </span>
      <ChevronUp :size="15" class="user-menu-chevron" :class="{ open }" />
    </button>
  </div>
</template>
