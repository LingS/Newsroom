<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ApiError } from '../api/client'
import { authApi } from '../api/auth'
import { clearAccessToken, setAccessToken } from '../api/session'

const router = useRouter(); const route = useRoute()
type AuthMode = 'login' | 'register' | 'change'
const mode = ref<AuthMode>('login'); const account = ref(''); const displayName = ref(''); const oldPassword = ref(''); const confirmPassword = ref(''); const password = ref(''); const error = ref(''); const submitting = ref(false)
const showOldPassword = ref(false); const showPassword = ref(false); const showConfirmPassword = ref(false)
const isChangePassword = computed(() => mode.value === 'change')
const title = computed(() => mode.value === 'register' ? '加入编辑部' : mode.value === 'change' ? '修改密码' : '进入编辑部')
const caption = computed(() => mode.value === 'change' ? '修改密码后，所有设备需要重新登录。' : '登录后继续使用多智能体新闻采编工作台。')
function modeFromPath(path: string): AuthMode { return path === '/register' ? 'register' : path === '/change-password' ? 'change' : 'login' }
watch(() => route.path, path => { mode.value = modeFromPath(path); error.value = ''; showOldPassword.value = false; showPassword.value = false; showConfirmPassword.value = false }, { immediate: true })
async function submit() {
  if (isChangePassword.value && (!oldPassword.value.trim() || !password.value.trim())) { error.value = '请输入原密码和新密码'; return }
  if (!isChangePassword.value && (!account.value.trim() || !password.value.trim() || (mode.value === 'register' && !displayName.value.trim()))) { error.value = mode.value === 'register' ? '请输入用户名、显示名称和密码' : '请输入用户名和密码'; return }
  if ((mode.value === 'register' || isChangePassword.value) && password.value.length < 8) { error.value = '密码长度需要为 8 至 128 个字符'; return }
  if ((mode.value === 'register' || isChangePassword.value) && password.value !== confirmPassword.value) { error.value = '两次输入的密码不一致'; return }
  if (submitting.value) return; submitting.value = true; error.value = ''
  try { if (isChangePassword.value) { await authApi.changePassword(oldPassword.value, password.value); clearAccessToken(); router.push('/login'); return }; if (mode.value === 'register') { await authApi.register(account.value.trim(), displayName.value.trim(), password.value); router.push('/login'); return }; const result = await authApi.login(account.value.trim(), password.value); setAccessToken(result.access_token); router.push('/tasks') } catch (e) { error.value = e instanceof ApiError ? e.message : e instanceof Error ? e.message : '认证失败，请稍后重试' } finally { submitting.value = false }
}
</script>
<template>
  <main class="auth-page"><div class="welcome-grain" /><section class="auth-card"><button class="auth-back" type="button" @click="router.push('/')">← 返回入口页</button><h1>{{ title }}</h1><p class="auth-intro">{{ caption }}</p>
    <div v-if="!isChangePassword" class="auth-tabs"><button :class="{ active: mode === 'login' }" @click="router.push('/login')">登录</button><button :class="{ active: mode === 'register' }" @click="router.push('/register')">注册</button></div>
    <label v-if="isChangePassword">原密码<div class="password-wrap"><input v-model="oldPassword" :type="showOldPassword ? 'text' : 'password'" autocomplete="current-password" placeholder="输入当前密码" /><button type="button" class="password-toggle" @click="showOldPassword = !showOldPassword">{{ showOldPassword ? '隐藏' : '显示' }}</button></div></label>
    <label v-if="!isChangePassword">用户名<input v-model="account" autocomplete="username" placeholder="3–64 位字母、数字、点、下划线或短横线" /></label><label v-if="mode === 'register'">显示名称<input v-model="displayName" autocomplete="name" placeholder="输入显示名称" /></label>
    <label>密码<div class="password-wrap"><input v-model="password" :type="showPassword ? 'text' : 'password'" :autocomplete="isChangePassword || mode === 'register' ? 'new-password' : 'current-password'" :placeholder="isChangePassword ? '输入新密码' : '输入密码'" /><button type="button" class="password-toggle" @click="showPassword = !showPassword">{{ showPassword ? '隐藏' : '显示' }}</button></div><small v-if="mode === 'register' || isChangePassword" class="password-hint">密码长度为 8 至 128 个字符</small></label>
    <label v-if="mode === 'register' || isChangePassword">确认密码<div class="password-wrap"><input v-model="confirmPassword" :type="showConfirmPassword ? 'text' : 'password'" autocomplete="new-password" placeholder="再次输入密码" /><button type="button" class="password-toggle" @click="showConfirmPassword = !showConfirmPassword">{{ showConfirmPassword ? '隐藏' : '显示' }}</button></div></label>
    <p v-if="error" class="auth-error">{{ error }}</p><button class="enter-button auth-submit" type="button" :disabled="submitting" @click="submit"><span>{{ submitting ? '处理中…' : isChangePassword ? '保存新密码' : mode === 'login' ? '登录' : '注册' }}</span><b>→</b></button>
    <p v-if="mode === 'register'" class="auth-foot">已有账号？ <RouterLink to="/login">返回登录</RouterLink></p><p v-if="mode === 'login'" class="auth-foot">还没有账号？ <RouterLink to="/register">注册账号</RouterLink></p>
  </section></main>
</template>
