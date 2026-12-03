<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api } from './api'
import type { RegistrationStatus, User } from './api'
import ModalShell from './components/ModalShell.vue'

const emit = defineEmits<{ close: [] }>()
const users = ref<User[]>([])
const registration = ref<RegistrationStatus | null>(null)
const regEnabled = ref(true)
const regQuota = ref(10)
const username = ref('')
const password = ref('')
const error = ref('')
const notice = ref('')
const busy = ref(false)

const registrationBadge = computed(() => {
  if (!registration.value) return ''
  if (!registration.value.enabled) return '已关闭'
  return registration.value.remaining > 0 ? '开放中' : '名额已满'
})

function accountSummary(user: User): string {
  if (user.role === 'admin') return '管理员'
  const origin = user.source === 'self' ? '自助注册' : '管理员创建'
  const state = user.disabled ? '已禁用' : user.must_change_password ? '待首次登录改密' : '使用中'
  return `${origin} · ${state}`
}

async function load() {
  const [userList, status] = await Promise.all([
    api<User[]>('/admin/users'),
    api<RegistrationStatus>('/admin/registration'),
  ])
  users.value = userList
  registration.value = status
  regEnabled.value = status.enabled
  regQuota.value = status.quota
}

async function saveRegistration() {
  busy.value = true
  error.value = ''
  notice.value = ''
  try {
    const quota = Math.max(0, Math.min(10000, Math.trunc(Number(regQuota.value))))
    const updated = await api<RegistrationStatus>('/admin/registration', {
      method: 'PUT',
      body: JSON.stringify({ enabled: regEnabled.value, quota }),
    })
    registration.value = updated
    regEnabled.value = updated.enabled
    regQuota.value = updated.quota
    notice.value = '自助注册设置已更新。'
  } catch (cause) {
    error.value = (cause as Error).message
  } finally {
    busy.value = false
  }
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
  <ModalShell title="账号管理" subtitle="管理自助注册名额与手动创建的同学账号" labelledby="accounts-title" close-label="关闭账号管理" size="md" @close="emit('close')">
    <section v-if="registration" class="registration-panel">
      <div class="registration-panel__head">
        <h3>自助注册管控</h3>
        <span :class="['registration-badge', { 'registration-badge--open': registration.open }]">{{ registrationBadge }}</span>
      </div>
      <p class="registration-panel__stats">
        已通过自助注册 {{ registration.used }} / {{ registration.quota }}（剩余 {{ registration.remaining }} 个名额；手动创建不占名额，禁用不返还）
      </p>
      <form class="registration-panel__controls" @submit.prevent="saveRegistration">
        <label class="registration-panel__toggle">
          <input v-model="regEnabled" type="checkbox" :disabled="busy" />
          开放新用户自助注册
        </label>
        <label class="registration-panel__quota">
          名额上限
          <input v-model.number="regQuota" type="number" min="0" max="10000" required :disabled="busy" />
        </label>
        <button class="provider-secondary" :disabled="busy">保存设置</button>
      </form>
    </section>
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
          <span>{{ accountSummary(user) }}</span>
        </div>
        <button v-if="user.role !== 'admin'" class="provider-secondary" :disabled="busy" @click="toggle(user)">
          {{ user.disabled ? '启用' : '禁用' }}
        </button>
      </div>
    </div>
  </ModalShell>
</template>
