<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ApiError } from '../api/client'
import { newsroomApi } from '../api/newsroom'
import NoticeBox from '../components/NoticeBox.vue'
import StatusBadge from '../components/StatusBadge.vue'
import type { TaskStatus, TaskSummary } from '../types'

const route = useRoute(); const router = useRouter()
const tasks = ref<TaskSummary[]>([]); const loading = ref(true); const error = ref('')
const page = ref(1); const pageSize = 10; const total = ref(0)
const keyword = ref(''); const status = ref(''); const searchText = ref(''); let requestSerial = 0; let timer: number | undefined
const statuses: Array<{ value: TaskStatus; label: string }> = [
  { value: 'CREATED', label: '待执行' }, { value: 'RUNNING', label: '运行中' }, { value: 'HUMAN_REVIEW', label: '待人工处理' },
  { value: 'PENDING_REVIEW', label: '待复核' }, { value: 'DELIVERED', label: '已交付' }, { value: 'FAILED', label: '失败' }, { value: 'TERMINATED', label: '已终止' },
]
const stageLabels: Record<string, string> = { created: '立项', chief_planning: '选题规划', research: '检索', editing: '编辑', fact_check: '核查', special_check: '专项核查', chief_review: '主编审核', revision_required: '退回修改', human_review: '人工审核', prepare_delivery: '准备交付', pending_review: '待复核', delivered: '已交付', error: '执行异常', terminated: '已终止' }
const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize))); const hasFilter = computed(() => Boolean(keyword.value || status.value))
const emptyTitle = computed(() => hasFilter.value ? '当前筛选无结果' : '还没有任何任务'); const emptyHint = computed(() => hasFilter.value ? '请调整状态或关键词后重试。' : '从“发起采编任务”开始创建第一条任务。')
function readQuery() { const rawPage = Number(route.query.page); page.value = Number.isFinite(rawPage) && rawPage > 0 ? Math.floor(rawPage) : 1; keyword.value = typeof route.query.keyword === 'string' ? route.query.keyword : ''; searchText.value = keyword.value; status.value = typeof route.query.status === 'string' ? route.query.status : '' }
async function loadTasks(silent = false) { const serial = ++requestSerial; if (!silent) loading.value = true; error.value = ''; try { const result = await newsroomApi.listTasks({ status: status.value || undefined, keyword: keyword.value || undefined, page: page.value, page_size: pageSize }); if (serial !== requestSerial) return; tasks.value = result.items; total.value = result.total } catch (e) { if (serial === requestSerial) error.value = messageOf(e) } finally { if (serial === requestSerial && !silent) loading.value = false } }
async function setQuery(next: { page?: number; keyword?: string; status?: string }) { const nextKeyword = next.keyword !== undefined ? next.keyword : keyword.value; const nextStatus = next.status !== undefined ? next.status : status.value; await router.push({ path: '/tasks', query: { page: String(next.page ?? page.value), ...(nextKeyword ? { keyword: nextKeyword } : {}), ...(nextStatus ? { status: nextStatus } : {}) } }) }
async function submitSearch() { await setQuery({ page: 1, keyword: searchText.value.trim() }) }; async function changeStatus() { await setQuery({ page: 1, status: status.value }) }; async function changePage(next: number) { if (next >= 1 && next <= totalPages.value) await setQuery({ page: next }) }
function openTask(taskId: string) { router.push(`/tasks/${encodeURIComponent(taskId)}`) }; function stageLabel(stage: string) { return stageLabels[stage] || stage || '服务端未提供' }; function formatTime(value: string) { return new Date(value).toLocaleString('zh-CN', { hour12: false }) }
function relativeTime(value: string) { const diff = Date.now() - new Date(value).getTime(); if (diff < 60_000) return '刚刚'; if (diff < 3_600_000) return `${Math.floor(diff / 60_000)} 分钟前`; if (diff < 86_400_000) return `${Math.floor(diff / 3_600_000)} 小时前`; return formatTime(value) }
function messageOf(e: unknown) { return e instanceof ApiError ? e.message : e instanceof Error ? e.message : '任务列表加载失败，请稍后重试' }
watch(() => route.query, () => { readQuery(); loadTasks() }, { deep: true, immediate: true }); onMounted(() => { timer = window.setInterval(() => loadTasks(true), 15000) }); onBeforeUnmount(() => { if (timer) window.clearInterval(timer) })
</script>

<template>
  <div class="page-heading task-page-heading"><div><div class="eyebrow">TASK WORKSPACE</div><h1>历史任务记录</h1><p>回顾每一次采编任务的状态、执行过程与交付结果。</p></div></div>
  <NoticeBox v-if="error" tone="error" title="任务列表加载失败" :text="error" />
  <section class="panel task-filter-panel"><div class="filter-field"><label for="task-status">状态</label><select id="task-status" v-model="status" @change="changeStatus"><option value="">全部状态</option><option v-for="item in statuses" :key="item.value" :value="item.value">{{ item.label }}</option></select></div><div class="filter-field filter-keyword"><label for="task-keyword">关键词</label><div class="search-box"><input id="task-keyword" v-model="searchText" placeholder="搜索任务号或选题…" @keyup.enter="submitSearch" /><button type="button" aria-label="搜索" @click="submitSearch">⌕</button></div></div><div class="filter-count">共 {{ total }} 条记录</div></section>
  <section class="panel task-history-panel"><div class="task-table-head"><span>任务号</span><span>选题</span><span>状态</span><span>当前阶段</span><span>创建时间</span><span>更新时间</span><span aria-hidden="true" /></div><div v-if="loading" class="state-block task-state"><strong>正在加载历史任务…</strong><span>正在从服务端获取任务记录。</span></div><div v-else-if="!tasks.length" class="state-block task-state"><strong>{{ emptyTitle }}</strong><span>{{ emptyHint }}</span><RouterLink v-if="!hasFilter" to="/tasks/new" class="btn btn-primary">发起第一条任务</RouterLink><button v-else class="btn btn-secondary" type="button" @click="router.push('/tasks')">清除筛选</button></div>
    <button v-for="task in tasks" :key="task.task_id" class="task-history-row" type="button" @click="openTask(task.task_id)"><span class="task-id" :title="task.task_id">{{ task.task_id }}</span><span class="task-topic" :title="task.topic"><strong>{{ task.topic }}</strong></span><StatusBadge :value="task.status" /><span class="task-stage">{{ stageLabel(task.current_stage) }}</span><span class="task-time">{{ formatTime(task.created_at) }}</span><span class="task-time">{{ relativeTime(task.updated_at) }}</span><span class="task-row-arrow" aria-hidden="true">&gt;&gt;&gt;</span></button>
    <div v-if="!loading && tasks.length" class="task-pagination"><span>显示第 {{ (page - 1) * pageSize + 1 }}–{{ Math.min(page * pageSize, total) }} 条，共 {{ total }} 条</span><div><button type="button" :disabled="page <= 1" @click="changePage(page - 1)">‹</button><button v-for="item in Math.min(totalPages, 5)" :key="item" type="button" :class="{ current: item === page }" @click="changePage(item)">{{ item }}</button><button type="button" :disabled="page >= totalPages" @click="changePage(page + 1)">›</button></div></div>
  </section>
</template>
