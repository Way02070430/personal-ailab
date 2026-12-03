<script setup lang="ts">
import { onMounted, onBeforeUnmount, ref } from 'vue'
import { api } from './api'
import type { AuthMeResponse, User } from './api'
import { BRAND_TAGLINE } from './brand'
import BrandMark from './components/BrandMark.vue'
import IcpFooter from './components/IcpFooter.vue'
import App from './App.vue'

const user = ref<User | null>(null)
const checking = ref(true)
const setupRequired = ref(false)
const registrationOpen = ref(false)
const mode = ref<'login' | 'register'>('login')
const username = ref('')
const password = ref('')
const confirmPassword = ref('')
const currentPassword = ref('')
const newPassword = ref('')
const repeatedPassword = ref('')
const error = ref('')
const notice = ref('')
const busy = ref(false)
const changing = ref(false)

function expired() {
  user.value = null
  changing.value = false
  password.value = ''
  confirmPassword.value = ''
  localStorage.removeItem('qwen-conversation')
}

function switchMode(next: 'login' | 'register') {
  mode.value = next
  error.value = ''
  notice.value = ''
  password.value = ''
  confirmPassword.value = ''
}

async function syncRegistrationOpen() {
  try {
    const result = await api<AuthMeResponse>('/auth/me')
    setupRequired.value = result.setup_required
    registrationOpen.value = Boolean(result.registration_open)
    if (!registrationOpen.value) mode.value = 'login'
  } catch (cause) {
    console.warn('Failed to refresh auth status:', cause)
  }
}

async function login() {
  error.value = ''
  notice.value = ''
  busy.value = true
  try {
    const result = await api<{ user: User }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username: username.value, password: password.value }),
    })
    user.value = result.user
    if (result.user.must_change_password) currentPassword.value = password.value
    password.value = ''
    localStorage.removeItem('qwen-conversation')
  } catch (cause) {
    error.value = (cause as Error).message
  } finally {
    busy.value = false
  }
}

async function register() {
  error.value = ''
  notice.value = ''
  if (password.value !== confirmPassword.value) {
    error.value = '两次输入的密码不一致。'
    return
  }
  busy.value = true
  try {
    const result = await api<{ user: User }>('/auth/register', {
      method: 'POST',
      body: JSON.stringify({ username: username.value, password: password.value }),
    })
    user.value = result.user
    password.value = ''
    confirmPassword.value = ''
    localStorage.removeItem('qwen-conversation')
  } catch (cause) {
    error.value = (cause as Error).message
    await syncRegistrationOpen()
  } finally {
    busy.value = false
  }
}

async function logout() {
  busy.value = true
  try {
    await api('/auth/logout', { method: 'POST' })
    expired()
    await syncRegistrationOpen()
  } catch (cause) {
    error.value = (cause as Error).message
  } finally {
    busy.value = false
  }
}

async function changePassword() {
  error.value = ''
  notice.value = ''
  if (newPassword.value !== repeatedPassword.value) {
    error.value = '两次新密码不一致。'
    return
  }
  busy.value = true
  try {
    await api('/auth/password', {
      method: 'PUT',
      body: JSON.stringify({ current_password: currentPassword.value, new_password: newPassword.value }),
    })
    expired()
    currentPassword.value = ''
    newPassword.value = ''
    repeatedPassword.value = ''
    notice.value = '密码已更新，请使用新密码登录。'
  } catch (cause) {
    error.value = (cause as Error).message
  } finally {
    busy.value = false
  }
}

onMounted(async () => {
  window.addEventListener('qwen-session-expired', expired)
  try {
    const result = await api<AuthMeResponse>('/auth/me')
    user.value = result.user
    setupRequired.value = result.setup_required
    registrationOpen.value = Boolean(result.registration_open)
  } catch (cause) {
    error.value = (cause as Error).message
  } finally {
    checking.value = false
  }
})

onBeforeUnmount(() => window.removeEventListener('qwen-session-expired', expired))
</script>

<template>
  <App v-if="user && !user.must_change_password && !changing" :user="user" @logout="logout" @password="changing = true" />
  <main v-else class="auth-page">
    <section class="auth-card">
      <div class="auth-brand"><BrandMark size="md" /></div>
      <p class="auth-eyebrow">{{ BRAND_TAGLINE }}</p>
      <p v-if="checking" role="status">正在恢复你的学习空间…</p>
      <template v-else-if="setupRequired">
        <h1>学习空间准备中</h1>
        <p>管理员尚未创建账号，请联系平台维护者。</p>
      </template>
      <form v-else-if="user && (user.must_change_password || changing)" @submit.prevent="changePassword">
        <h1>{{ user.must_change_password ? '设置你的密码' : '修改密码' }}</h1>
        <p>{{ user.must_change_password ? '首次登录需要更换初始密码。' : '更新后，所有设备都需要重新登录。' }}</p>
        <label>当前密码<input v-model="currentPassword" type="password" autocomplete="current-password" required maxlength="128" /></label>
        <label>新密码<input v-model="newPassword" type="password" autocomplete="new-password" required minlength="12" maxlength="128" placeholder="至少 12 个字符" /></label>
        <label>再次输入新密码<input v-model="repeatedPassword" type="password" autocomplete="new-password" required minlength="12" maxlength="128" /></label>
        <p v-if="error" class="provider-error" role="alert">{{ error }}</p>
        <button class="provider-primary" :disabled="busy">{{ busy ? '正在更新…' : '保存新密码' }}</button>
        <button class="auth-back" type="button" :disabled="busy" @click="user?.must_change_password ? logout() : changing = false">
          {{ user.must_change_password ? '退出登录' : '返回学习空间' }}
        </button>
      </form>
      <template v-else>
        <div v-if="registrationOpen" class="auth-tabs" role="tablist" aria-label="登录或注册">
          <button
            type="button"
            role="tab"
            data-mode="login"
            :aria-selected="mode === 'login'"
            :class="['auth-tab', { active: mode === 'login' }]"
            :disabled="busy"
            @click="switchMode('login')"
          >
            登录
          </button>
          <button
            type="button"
            role="tab"
            data-mode="register"
            :aria-selected="mode === 'register'"
            :class="['auth-tab', { active: mode === 'register' }]"
            :disabled="busy"
            @click="switchMode('register')"
          >
            注册新账号
          </button>
        </div>
        <form v-if="registrationOpen && mode === 'register'" @submit.prevent="register">
          <h1>创建你的学习空间</h1>
          <p>注册后可直接进入平台体验技术问答与代码学习。</p>
          <label>用户名<input v-model="username" autocomplete="username" required minlength="3" maxlength="32" pattern="[a-z0-9][a-z0-9_.\-]{2,31}" placeholder="3～32 位小写字母、数字等" autofocus /></label>
          <label>密码<input v-model="password" type="password" autocomplete="new-password" required minlength="12" maxlength="128" placeholder="至少 12 个字符" /></label>
          <label>确认密码<input v-model="confirmPassword" type="password" autocomplete="new-password" required minlength="12" maxlength="128" placeholder="再次输入密码" /></label>
          <p v-if="error" class="provider-error" role="alert">{{ error }}</p>
          <button class="provider-primary" :disabled="busy">{{ busy ? '正在创建…' : '创建账号并进入' }}</button>
          <p class="auth-footnote">注册成功后将直接进入学习空间，请妥善保管密码。</p>
        </form>
        <form v-else @submit.prevent="login">
          <h1>回到你的学习空间</h1>
          <p>登录后继续技术问答和代码学习。</p>
          <label>用户名<input v-model="username" autocomplete="username" required maxlength="32" :placeholder="registrationOpen ? '输入你的用户名' : '管理员为你创建的用户名'" autofocus /></label>
          <label>密码<input v-model="password" type="password" autocomplete="current-password" required maxlength="128" /></label>
          <p v-if="error" class="provider-error" role="alert">{{ error }}</p>
          <p v-if="notice" class="auth-notice" role="status">{{ notice }}</p>
          <button class="provider-primary" :disabled="busy">{{ busy ? '正在登录…' : '进入学习空间' }}</button>
          <p class="auth-footnote">{{ registrationOpen ? '还没有账号？可切换到上方“注册新账号”。' : '仅限受邀使用。需要账号或忘记密码，请联系管理员。' }}</p>
        </form>
      </template>
    </section>
    <IcpFooter variant="auth" />
  </main>
</template>
