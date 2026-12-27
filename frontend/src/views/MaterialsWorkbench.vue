<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ApiError } from '../api/client'
import { newsroomApi } from '../api/newsroom'
import NoticeBox from '../components/NoticeBox.vue'
import ConfirmDialog from '../components/ConfirmDialog.vue'
import type { KnowledgeDocument, KnowledgeSearchResult } from '../types'

const documents = ref<KnowledgeDocument[]>([]); const results = ref<KnowledgeSearchResult[]>([]); const loading = ref(false); const uploading = ref(false); const error = ref(''); const notice = ref(''); const query = ref(''); const selected = ref<KnowledgeDocument | null>(null)
const fileInput = ref<HTMLInputElement | null>(null)
function messageOf(e: unknown) { return e instanceof ApiError ? e.message : e instanceof Error ? e.message : '操作失败，请稍后重试' }
async function load() { loading.value = true; error.value = ''; try { documents.value = await newsroomApi.listDocuments() } catch (e) { error.value = messageOf(e) } finally { loading.value = false } }
async function upload(event: Event) { const input = event.target as HTMLInputElement; const file = input.files?.[0]; if (!file) return; uploading.value = true; error.value = ''; try { const item = await newsroomApi.uploadDocument(file); notice.value = `${item.filename} 已上传并完成处理`; await load() } catch (e) { error.value = messageOf(e) } finally { uploading.value = false; input.value = '' } }
async function remove() { if (!selected.value) return; try { await newsroomApi.deleteDocument(selected.value.document_id); notice.value = '资料已删除'; selected.value = null; await load() } catch (e) { error.value = messageOf(e) } }
async function search() { if (!query.value.trim()) { results.value = []; return }; try { results.value = (await newsroomApi.searchDocuments(query.value)).items } catch (e) { error.value = messageOf(e) } }
function size(bytes: number) { return bytes < 1024 * 1024 ? `${Math.ceil(bytes / 1024)} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB` }
onMounted(load)
</script>
<template>
  <div class="page-heading"><div><div class="eyebrow">MATERIALS WORKSPACE</div><h1>资料库</h1><p>管理供记者和事实核查使用的内部资料。</p></div></div>
  <NoticeBox v-if="error" tone="error" title="资料库操作失败" :text="error" /><NoticeBox v-if="notice" tone="success" title="操作成功" :text="notice" />
  <section class="panel materials-toolbar"><div><h2>上传资料</h2><p class="helper">支持 PDF、DOCX、TXT，单文件最大 10 MB。</p></div><label class="btn btn-primary upload-button">{{ uploading ? '处理中…' : '选择文件上传' }}<input ref="fileInput" type="file" accept=".pdf,.docx,.txt" :disabled="uploading" @change="upload" /></label></section>
  <section class="panel"><div class="panel-title"><h2>资料列表</h2><button class="btn btn-secondary" @click="load">↻ 刷新</button></div><div v-if="loading" class="state-block">正在加载资料…</div><div v-else-if="!documents.length" class="state-block"><strong>暂无资料</strong><span>上传 PDF、DOCX 或 TXT 后，资料会显示在这里。</span></div><div v-else class="document-table"><div class="document-head"><span>文件名</span><span>类型</span><span>大小</span><span>处理状态</span><span>操作</span></div><div v-for="doc in documents" :key="doc.document_id" class="document-row"><div><strong>{{ doc.filename }}</strong><small>{{ doc.document_id }}</small><small v-if="doc.error_message" class="error-text">{{ doc.error_message }}</small></div><span>{{ doc.file_type.toUpperCase() }}</span><span>{{ size(doc.file_size) }}</span><span class="doc-status" :class="doc.status.toLowerCase()">{{ doc.status === 'PROCESSED' ? '已处理' : doc.status === 'FAILED' ? '处理失败' : doc.status }}</span><button class="btn btn-danger-outline" @click="selected = doc">删除</button></div></div></section>
  <section class="panel search-panel"><div class="panel-title"><div><h2>内部资料检索</h2><p class="helper">检索结果仅来自已处理的内部资料。</p></div><div class="search-controls"><input v-model="query" placeholder="输入关键词" @keyup.enter="search" /><button class="btn btn-secondary" @click="search">检索</button></div></div><div v-if="!results.length" class="muted">暂无检索结果</div><div v-for="result in results" :key="result.chunk_id" class="search-result"><div><strong>{{ result.filename }}</strong><small>片段 {{ result.chunk_index + 1 }} · 相关度 {{ result.score }}</small></div><p>{{ result.snippet }}</p></div></section>
  <ConfirmDialog v-if="selected" title="删除这份资料？" :message="`删除后将同步移除 ${selected.filename} 及其检索索引，历史证据记录仍以来源标识保留。`" confirm-text="确认删除" @cancel="selected = null" @confirm="remove" />
</template>
