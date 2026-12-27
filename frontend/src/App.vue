<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import UserMenu from './components/UserMenu.vue'
import { newsroomApi } from './api/newsroom'
import type { HealthInfo } from './types'

const route = useRoute()
const router = useRouter()
const currentTaskId = computed(() => typeof route.params.taskId === 'string' ? route.params.taskId : '')
const isStandalone = computed(() => ['/', '/auth', '/login', '/register', '/change-password'].includes(route.path))
const health = ref<HealthInfo | null>(null)
const healthFailed = ref(false)

const llmText = computed(() => !health.value ? (healthFailed.value ? '服务未连接' : '检测中…') : health.value.llm_configured ? 'LLM 已配置' : 'LLM 未配置')
const searchText = computed(() => !health.value ? (healthFailed.value ? '服务未连接' : '检测中…') : health.value.search_configured ? '检索已配置' : '检索未配置')
const llmTone = computed(() => !health.value ? 'unknown' : health.value.llm_configured ? 'ok' : 'bad')
const searchTone = computed(() => !health.value ? 'unknown' : health.value.search_configured ? 'ok' : 'bad')
const modelName = computed(() => health.value?.llm_model || '—')
const revisionCap = computed(() => health.value?.max_revision_rounds ?? '—')

function goBack() {
  if (window.history.state?.back) router.back()
  else router.push('/tasks')
}

onMounted(async () => {
  try { health.value = await newsroomApi.health() } catch { healthFailed.value = true }
})
window.addEventListener('newsroom-auth-expired', () => { if (!['/', '/auth', '/login', '/register', '/change-password'].includes(route.path)) router.replace('/login') })
</script>

<template>
  <div v-if="isStandalone" class="welcome-shell"><RouterView /></div>
  <div v-else class="app-shell">
    <header class="topbar">
      <UserMenu />
      <div>
        <div class="brand-name">多智能体新闻编辑部</div>
        <div class="brand-subtitle">Research · Write · Verify · Deliver</div>
      </div>
      <div class="topbar-spacer" />
      <span class="connection-pill" :class="`pill-${llmTone}`"><i /> {{ llmText }}</span>
      <span class="connection-pill" :class="`pill-${searchTone}`"><i /> {{ searchText }}</span>
      <span class="connection-pill connection-pill-neutral">模型 {{ modelName }}</span>
      <span class="connection-pill connection-pill-neutral">修改轮次上限 {{ revisionCap }}</span>
    </header>
    <div class="shell-body">
      <aside class="sidebar">
        <div class="nav-label">WORKSPACE</div>
        <RouterLink to="/tasks" class="nav-item" active-class="active"><span>▣</span>任务记录</RouterLink>
        <RouterLink to="/tasks/new" class="nav-item" active-class="active"><span>＋</span>发起采编任务</RouterLink>
        <RouterLink v-if="currentTaskId" :to="`/tasks/${currentTaskId}/article`" class="nav-item" active-class="active"><span>▤</span>稿件工作台</RouterLink>
        <RouterLink to="/materials" class="nav-item" active-class="active"><span>▣</span>资料库</RouterLink>
      </aside>
      <main class="main-area">
        <button class="back-link" type="button" @click="goBack">&lt; 返回</button>
        <RouterView />
      </main>
    </div>
  </div>
</template>
