<script setup lang="ts">
import { computed, onMounted, onBeforeUnmount, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ApiError } from '../api/client'
import { newsroomApi } from '../api/newsroom'
import NoticeBox from '../components/NoticeBox.vue'
import StatusBadge from '../components/StatusBadge.vue'
import ConfirmDialog from '../components/ConfirmDialog.vue'
import type { ArticleVersion, ArticleVersionSummary, FactCheckReport, SpecialCheckReport, TaskDetail } from '../types'

const route = useRoute(); const taskId = computed(() => String(route.params.taskId))
const task = ref<TaskDetail | null>(null); const article = ref<ArticleVersion | null>(null); const versions = ref<ArticleVersionSummary[]>([])
const factReport = ref<FactCheckReport | null>(null); const specialReport = ref<SpecialCheckReport | null>(null)
const title = ref(''); const content = ref(''); const changeSummary = ref(''); const editing = ref(false); const saving = ref(false); const loading = ref(true); const error = ref(''); const notice = ref(''); const showTerminate = ref(false); const exportFormat = ref<'txt' | 'md' | 'docx' | 'zip'>('md'); let timer: number | undefined
const canEdit = computed(() => task.value && ['HUMAN_REVIEW', 'PENDING_REVIEW'].includes(task.value.status))
const canExport = computed(() => task.value && ['PENDING_REVIEW', 'DELIVERED'].includes(task.value.status))
const plan = computed(() => task.value?.editorial_plan ?? null)
const summaryExpanded = ref(false)
const shortSummary = computed(() => {
  const text = article.value?.change_summary ?? ''
  return text.length > 120 ? `${text.slice(0, 120)}…` : text
})
const summaryTruncated = computed(() => (article.value?.change_summary ?? '').length > 120)
const planBlocks = computed(() => {
  const current = plan.value
  if (!current) return []
  return [
    { title: '报道角度', items: current.reporting_angles },
    { title: '资料需求', items: current.research_tasks },
    { title: '文章结构', items: current.article_outline },
    { title: '核查要点', items: current.verification_points },
  ]
})

async function load(silent = false) { if (!silent) loading.value = true; error.value = ''; try { task.value = await newsroomApi.getTask(taskId.value); article.value = await newsroomApi.currentArticle(taskId.value); versions.value = (await newsroomApi.versions(taskId.value)).items; if (!silent || !editing.value) { title.value = article.value.title; content.value = article.value.content } const [fact, special] = await Promise.allSettled([newsroomApi.factCheckReports(taskId.value, article.value.version_number), newsroomApi.specialCheckReports(taskId.value, article.value.version_number)]); factReport.value = fact.status === 'fulfilled' ? fact.value[0] || null : null; specialReport.value = special.status === 'fulfilled' ? special.value[0] || null : null } catch (e) { error.value = messageOf(e) } finally { loading.value = false } }
async function switchVersion(version: number) { try { article.value = await newsroomApi.articleVersion(taskId.value, version); title.value = article.value.title; content.value = article.value.content; editing.value = false } catch (e) { error.value = messageOf(e) } }
async function save() { if (!article.value || !title.value.trim() || !content.value.trim() || !changeSummary.value.trim() || saving.value) { error.value = '标题、正文和修改说明均不能为空'; return }; saving.value = true; error.value = ''; try { task.value = await newsroomApi.saveArticle(taskId.value, { base_version: article.value.version_number, title: title.value, content: content.value, change_summary: changeSummary.value }); notice.value = '新版本已保存，正在重新进行必要检查'; editing.value = false; await load() } catch (e) { error.value = messageOf(e) } finally { saving.value = false } }
async function review(decision: string) { if (!task.value) return; saving.value = true; try { task.value = await newsroomApi.humanReview(taskId.value, { decision, comments: decision === 'APPROVE' ? '用户确认继续交付' : undefined, revision_reason: decision === 'REQUEST_EDIT' ? '用户要求修改稿件' : undefined, revision_requirements: decision === 'REQUEST_EDIT' ? ['请根据审核意见修改'] : [] }); notice.value = '人工操作已提交，页面将跟随服务端状态更新'; await load() } catch (e) { error.value = messageOf(e) } finally { saving.value = false } }
async function terminate() { showTerminate.value = false; try { await newsroomApi.cancel(taskId.value); task.value = await newsroomApi.getTask(taskId.value); notice.value = '任务已终止' } catch (e) { error.value = messageOf(e) } }
async function exportFile() { try { let blob: Blob; try { blob = await newsroomApi.exportArticle(taskId.value, exportFormat.value) } catch (e) { if (!(e instanceof ApiError) || ![404, 405].includes(e.status)) throw e; blob = await newsroomApi.exportDelivery(taskId.value) } const url = URL.createObjectURL(blob); const anchor = document.createElement('a'); anchor.href = url; anchor.download = `newsroom_${article.value?.article_id || taskId.value}_v${article.value?.version_number || 'current'}.${exportFormat.value}`; anchor.click(); URL.revokeObjectURL(url); notice.value = '文件已开始下载' } catch (e) { error.value = messageOf(e) } }
function messageOf(e: unknown) { return e instanceof ApiError ? e.message : e instanceof Error ? e.message : '操作失败，请稍后重试' }
function hostOf(url?: string | null) {
  if (!url) return ''
  try { return new URL(url).hostname.replace(/^www\./, '') } catch { return '' }
}
function safeHttpUrl(url?: string | null) {
  if (!url) return undefined
  try {
    const parsed = new URL(url)
    return parsed.protocol === 'http:' || parsed.protocol === 'https:' ? parsed.href : undefined
  } catch { return undefined }
}
const RESULT_LABELS: Record<string, string> = { VERIFIED: '已核实', PARTIALLY_VERIFIED: '部分核实', CONTRADICTED: '存在冲突', UNVERIFIED: '无法核实' }
function resultLabel(result: string) { return RESULT_LABELS[result] ?? result }
function claimTone(result: string) {
  if (result === 'VERIFIED') return 'claim-ok'
  if (result === 'PARTIALLY_VERIFIED') return 'claim-warn'
  if (result === 'CONTRADICTED') return 'claim-bad'
  return 'claim-muted'
}
onMounted(() => { load(); timer = window.setInterval(() => { if (task.value && ['RUNNING', 'HUMAN_REVIEW'].includes(task.value.status)) load(true) }, 8000) }); onBeforeUnmount(() => { if (timer) window.clearInterval(timer) })
</script>

<template>
  <div class="page-heading"><div><div class="eyebrow">ARTICLE WORKSPACE</div><h1>稿件工作台</h1><p>稿件、版本、审核结果和导出操作都锚定当前稿件版本。</p></div><RouterLink to="/tasks" class="btn btn-secondary">返回任务</RouterLink></div>
  <NoticeBox v-if="error" tone="error" title="操作未完成" :text="error" /><NoticeBox v-if="notice" tone="success" title="操作成功" :text="notice" />
  <div v-if="loading" class="panel state-block">正在加载稿件…</div><div v-else-if="!article || !task" class="panel state-block"><strong>稿件尚未生成</strong><span>请等待记者和编辑节点完成处理。</span></div>
  <template v-else><section class="panel article-header"><div><div class="article-meta"><span>任务 {{ task.task_id }}</span><span>当前版本 v{{ article.version_number }}</span><StatusBadge :value="task.status" /></div><h2>{{ article.title }}</h2><p>由 {{ article.editor_name }} 生成 · {{ new Date(article.created_at).toLocaleString() }} · {{ summaryExpanded ? article.change_summary : shortSummary }}<button v-if="summaryTruncated" class="inline-toggle" type="button" @click="summaryExpanded = !summaryExpanded">{{ summaryExpanded ? '收起' : '展开' }}</button></p></div><div class="article-actions"><button v-if="canEdit" class="btn btn-primary" @click="editing = !editing">{{ editing ? '取消编辑' : '手动编辑' }}</button><select v-model="exportFormat" :disabled="!canExport"><option value="md">Markdown（.md）</option><option value="txt">纯文本（.txt）</option><option value="docx">Word 文档（.docx）</option><option value="zip">打包下载（.zip）</option></select><button class="btn btn-secondary" :disabled="!canExport" @click="exportFile">导出稿件</button></div></section>
    <NoticeBox v-if="task.editor_source_issues?.length" tone="warning" :title="`需补充的资料（${task.editor_source_issues.length} 处）`" text="编辑阶段发现以下表述缺少权威来源，建议补采原文后再核查。">
      <ol class="issue-list"><li v-for="(issue, index) in task.editor_source_issues" :key="index">{{ issue }}</li></ol>
    </NoticeBox>
    <section v-if="plan" class="panel plan-panel">
      <details>
        <summary><h3>选题规划</h3><span class="soft-label">由主编 Agent 生成</span></summary>
        <div class="plan-body">
          <div class="plan-block plan-analysis"><h4>选题分析</h4><p>{{ plan.topic_analysis }}</p></div>
          <div v-for="block in planBlocks" :key="block.title" class="plan-block">
            <h4>{{ block.title }}</h4>
            <ul v-if="block.items?.length"><li v-for="(item, index) in block.items" :key="index">{{ item }}</li></ul>
            <p v-else class="muted">未提供</p>
          </div>
        </div>
      </details>
    </section>
    <div class="article-layout"><section class="panel article-content"><div v-if="editing" class="editor-form"><label>标题<input v-model="title" maxlength="500" /></label><label>正文<textarea v-model="content" class="article-editor"></textarea></label><label>修改说明<input v-model="changeSummary" maxlength="400" placeholder="说明本次修改内容（不超过 400 字）" /></label><NoticeBox tone="info" title="保存后将生成新版本" text="新版本会重新进入必要的事实核查和审核流程。" /><button class="btn btn-primary" :disabled="saving" @click="save">{{ saving ? '保存中…' : '保存为新版本' }}</button></div><article v-else><h3>{{ article.title }}</h3><div class="article-body article-scroll">{{ article.content }}</div></article></section>
      <aside class="article-side"><section class="panel"><div class="panel-title"><h3>版本历史</h3><span class="soft-label">{{ versions.length }} 个版本</span></div><button v-for="version in versions" :key="version.version_number" class="version-row" :class="{ current: version.version_number === article.version_number }" @click="switchVersion(version.version_number)"><strong>v{{ version.version_number }}</strong><span>{{ version.editor_name }}</span><small :title="version.change_summary">{{ version.change_summary }}</small></button></section><section class="panel review-card"><h3>审核摘要</h3><div class="review-item"><span>事实核查</span><strong>{{ factReport?.overall_result || task.latest_fact_check?.overall_result || '暂无结果' }}</strong><small v-if="factReport">关联 v{{ factReport.article_version }} · {{ factReport.claims.length }} 条主张</small><small v-else-if="task.latest_fact_check">关联 v{{ task.latest_fact_check.article_version }}</small></div><div class="review-item"><span>专项检查</span><strong>{{ specialReport?.result || task.latest_special_check?.result || '暂无结果' }}</strong><small v-if="specialReport">关联 v{{ specialReport.article_version }} · {{ specialReport.issues.length }} 个问题</small><small v-else-if="task.latest_special_check">关联 v{{ task.latest_special_check.article_version }}</small></div><div class="review-item"><span>综合审核</span><strong>{{ task.delivery ? '已准备交付' : '以任务状态为准' }}</strong></div></section><section v-if="factReport" class="panel report-card"><div class="panel-title"><h3>事实主张与证据</h3><span class="soft-label">{{ factReport.claims.length }} 条主张 · v{{ factReport.article_version }}</span></div><div class="claim-list"><div v-for="claim in factReport.claims" :key="claim.claim" class="claim-item" :class="claimTone(claim.result)"><strong>{{ resultLabel(claim.result) }} · {{ claim.claim }}</strong><p class="claim-reason">{{ claim.reason }}</p><details v-for="evidence in claim.evidence" :key="evidence.source_id + evidence.supporting_excerpt" class="claim-evidence"><summary><span class="evidence-no">{{ evidence.source_id }}</span><span class="evidence-host">{{ hostOf(evidence.url) || '内部资料' }}</span></summary><p>{{ evidence.supporting_excerpt }}</p><a v-if="safeHttpUrl(evidence.url)" :href="safeHttpUrl(evidence.url)" target="_blank" rel="noreferrer">打开原文 ↗</a></details></div></div></section><section v-if="specialReport" class="panel report-card"><h3>专项检查问题</h3><div v-for="issue in specialReport.issues" :key="issue.category + issue.description" class="claim-item"><strong>{{ issue.severity }} · {{ issue.category }}</strong><p>{{ issue.description }}</p><small v-if="issue.suggestion">建议：{{ issue.suggestion }}</small></div></section><section v-if="!factReport && !specialReport" class="panel unavailable-card"><h3>证据与详细报告</h3><p>当前后端未返回该版本的详细报告；页面不会用摘要推测证据结论。</p></section></aside>
    </div>
    <section v-if="task.status === 'HUMAN_REVIEW'" class="panel human-actions"><div><h3>人工处理</h3><p>请根据稿件和服务端返回的审核信息选择后续操作。</p></div><div><button class="btn btn-secondary" :disabled="saving" @click="review('REQUEST_RESEARCH')">退回补充资料</button><button class="btn btn-secondary" :disabled="saving" @click="review('REQUEST_EDIT')">退回修改</button><button class="btn btn-primary" :disabled="saving" @click="review('APPROVE')">继续交付</button><button class="btn btn-danger-outline" @click="showTerminate = true">终止任务</button></div></section>
  </template>
  <ConfirmDialog v-if="showTerminate" title="终止当前任务？" message="终止后任务不会继续推进，已产生的稿件和执行日志仍会保留。" confirm-text="确认终止" @cancel="showTerminate = false" @confirm="terminate" />
</template>
