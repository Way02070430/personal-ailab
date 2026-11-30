<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { api } from './api'
import type { User } from './api'
import ModalShell from './components/ModalShell.vue'

const emit = defineEmits<{ close: [] }>()
const users = ref<User[]>([])
const username = ref('')
const password = ref('')
const error = ref('')
const notice = ref('')
const busy = ref(false)

async function load() {
  users.value = await api<User[]>('/admin/users')
}

async function create() {
  busy.value = true
  error.value = ''
  notice.value = ''
  try {
    await api('/admin/users', { method: 'POST', body: JSON.stringify({ username: username.value, password: password.value }) })
    username.value = ''
    password.value = ''
    await load()
    notice.value = '账号已创建。请私下告知对方用户名和初始密码，首次登录需要修改密码。'
  } catch (cause) {
    error.value = (cause as Error).message
  } finally {
    busy.value = false
  }
}

async function toggle(user: User) {
  busy.value = true
  error.value = ''
  try {
    await api(`/admin/users/${user.id}`, { method: 'PATCH', body: JSON.stringify({ disabled: !user.disabled }) })
    await load()
  } catch (cause) {
    error.value = (cause as Error).message
  } finally {
    busy.value = false
  }
}

onMounted(() => {
  load().catch((cause) => { error.value = cause.message })
})
</script>

<template>
  <ModalShell title="账号管理" subtitle="为同学创建独立的学习空间" labelledby="accounts-title" close-label="关闭账号管理" size="md" @close="emit('close')">
    <form class="cloud-form" @submit.prevent="create">
      <label>用户名<input v-model="username" required minlength="3" maxlength="32" pattern="[a-z0-9][a-z0-9_.\-]{2,31}" placeholder="3～32 位小写字母、数字等" autocomplete="off" /></label>
      <label>初始密码<input v-model="password" type="password" required minlength="12" maxlength="128" placeholder="至少 12 个字符" autocomplete="new-password" /></label>
      <button class="provider-primary" :disabled="busy">创建同学账号</button>
    </form>
    <p v-if="error" class="provider-error" role="alert">{{ error }}</p>
    <p v-if="notice" class="auth-notice" role="status">{{ notice }}</p>
    <div class="account-list">
      <div v-for="user in users" :key="user.id">
        <div>
          <strong>{{ user.username }}</strong>
          <span>{{ user.role === 'admin' ? '管理员' : user.disabled ? '已禁用' : user.must_change_password ? '待首次登录改密' : '使用中' }}</span>
        </div>
        <button v-if="user.role !== 'admin'" class="provider-secondary" :disabled="busy" @click="toggle(user)">
          {{ user.disabled ? '启用' : '禁用' }}
        </button>
      </div>
    </div>
  </ModalShell>
</template>
