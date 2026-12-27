<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { getAccessToken, restoreSession } from '../api/session'

const router = useRouter()
const now = ref(new Date())
let timer: number | undefined

const weekdays = ['星期日', '星期一', '星期二', '星期三', '星期四', '星期五', '星期六']
const pad = (value: number) => String(value).padStart(2, '0')
function formatNow(date: Date) {
  return `${date.getFullYear()}年${pad(date.getMonth() + 1)}月${pad(date.getDate())}日 ${weekdays[date.getDay()]} ${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`
}
async function enterNewsroom() {
  const authenticated = Boolean(getAccessToken()) || await restoreSession()
  router.push(authenticated ? '/tasks' : '/auth')
}
function openAuth() { router.push('/auth') }

onMounted(() => { timer = window.setInterval(() => { now.value = new Date() }, 1000) })
onBeforeUnmount(() => { if (timer) window.clearInterval(timer) })
</script>

<template>
  <main class="welcome-page">
    <div class="welcome-grain" />
    <header class="welcome-topline">
      <span>{{ formatNow(now) }}</span>
      <button class="auth-link" type="button" @click="openAuth">登录 / 注册</button>
    </header>

    <section class="welcome-hero">
      <div class="newsroom-badge"><span class="badge-icon">✦</span><span>The AI Newsroom</span></div>
      <h1><span>多智能体</span><span>新闻编辑部</span></h1>
      <p class="welcome-kicker">Research · Write · Verify · Deliver</p>
      <div class="welcome-rule"><span /><i /><span /></div>
      <p class="welcome-description">Bring your news tasks and editorial workflows into one multi-agent newsroom built to research, write and verify stories automatically.</p>
      <button class="enter-button" type="button" @click="enterNewsroom"><span>进入编辑部</span><b>→</b></button>
    </section>

    <footer class="welcome-footer"><span>AI · REPORT · VERIFY · REVIEW</span><span>USER-CONTROLLED DELIVERY</span></footer>
  </main>
</template>
