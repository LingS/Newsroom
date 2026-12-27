<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { authApi } from '../api/auth'
import { clearAccessToken } from '../api/session'
import type { UserInfo } from '../types'

const router = useRouter()
const user = ref<UserInfo | null>(null)
const open = ref(false)
const quitting = ref(false)
let closeTimer: number | undefined

function enter() { if (closeTimer) window.clearTimeout(closeTimer); open.value = true }
function leave() { closeTimer = window.setTimeout(() => { open.value = false }, 150) }

onMounted(async () => {
  try { user.value = await authApi.me() } catch { user.value = null }
})

async function logout() {
  if (quitting.value) return
  quitting.value = true
  try { await authApi.logout() } catch { /* 服务端失败也照常退出本地会话 */ }
  clearAccessToken()
  open.value = false
  quitting.value = false
  router.push('/')
}
</script>

<template>
  <div class="user-menu" @mouseenter="enter" @mouseleave="leave">
    <button class="user-avatar" type="button" :aria-label="user ? `${user.display_name} 的账号菜单` : '账号菜单'" @click="open = !open">
      <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="8.2" r="3.6" /><path d="M4.8 20c0-3.7 3.2-6.4 7.2-6.4s7.2 2.7 7.2 6.4" /></svg>
    </button>
    <div v-if="open" class="user-dropdown">
      <div class="user-meta">
        <strong>{{ user?.display_name || '未获取到账号' }}</strong>
        <small v-if="user?.username">@{{ user.username }}</small>
      </div>
      <button class="user-logout" type="button" @click="router.push('/change-password'); open = false">修改密码</button>
      <button class="user-logout" type="button" :disabled="quitting" @click="logout">{{ quitting ? '正在退出…' : '退出登录' }}</button>
    </div>
  </div>
</template>
