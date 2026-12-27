<script setup lang="ts">
import { computed } from 'vue'
const props = defineProps<{ value: string | null | undefined }>()
const labels: Record<string, string> = { CREATED: '待执行', RUNNING: '运行中', HUMAN_REVIEW: '待人工处理', PENDING_REVIEW: '待复核', DELIVERED: '已交付', FAILED: '失败', TERMINATED: '已终止' }
const label = computed(() => labels[props.value || ''] || props.value || '未知状态')
</script>
<template><span class="status-badge" :class="`status-${(value || 'unknown').toLowerCase()}`"><i />{{ label }}</span></template>
