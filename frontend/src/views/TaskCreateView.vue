<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ApiError } from '../api/client'
import { newsroomApi } from '../api/newsroom'
import NoticeBox from '../components/NoticeBox.vue'
import type { TaskCreateRequest } from '../types'
const router = useRouter(); const form = ref<TaskCreateRequest>({ topic: '', description: '', requirements: { style: '客观新闻报道', target_length: 1500, focus: [] } }); const focusText = ref(''); const submitting = ref(false); const error = ref('')
async function createTask() { if (!form.value.topic.trim()) { error.value = '请填写新闻选题'; return }; if (submitting.value) return; submitting.value = true; error.value = ''; form.value.requirements.focus = focusText.value.split(/[,，\n]/).map(item => item.trim()).filter(Boolean); try { const result = await newsroomApi.createTask(form.value); await router.push(`/tasks/${encodeURIComponent(result.task_id)}`) } catch (e) { error.value = e instanceof ApiError ? e.message : e instanceof Error ? e.message : '任务创建失败，请稍后重试' } finally { submitting.value = false } }
</script>
<template>
  <div class="page-heading"><div><div class="eyebrow">NEW ASSIGNMENT</div><h1>发起采编任务</h1><p>提交选题和报道要求后，由主编 Agent 制定采编计划。</p></div><RouterLink to="/tasks" class="btn btn-secondary">返回历史记录</RouterLink></div>
  <NoticeBox v-if="error" tone="error" title="任务未创建" :text="error" /><section class="panel create-task-panel"><div class="panel-title"><h2>任务信息</h2><span class="soft-label">用户操作</span></div><label>新闻选题 <em>*</em><input v-model="form.topic" maxlength="500" placeholder="例如：某项公共政策的影响" /></label><label>补充说明<textarea v-model="form.description" maxlength="5000" placeholder="报道背景、侧重点、已知线索"></textarea></label><div class="form-grid"><label>写作风格<input v-model="form.requirements.style" /></label><label>目标字数<input v-model.number="form.requirements.target_length" type="number" min="200" max="5000" /></label></div><label>关注角度（逗号分隔）<input v-model="focusText" placeholder="人物、时间、数字、政策影响" /></label><div class="create-task-actions"><p class="helper">创建成功后将进入任务详情页。后台执行、阶段推进和可用操作均以服务端返回为准。</p><button class="btn btn-primary" :disabled="submitting" type="button" @click="createTask">{{ submitting ? '正在创建…' : '开始采编' }}</button></div></section>
</template>
