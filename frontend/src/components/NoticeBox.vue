<script setup lang="ts">
defineProps<{ tone?: 'info' | 'warning' | 'error' | 'success'; title: string; text?: string }>()
</script>
<template><div class="notice" :class="`notice-${tone || 'info'}`"><strong>{{ title }}</strong><span v-if="text">{{ text }}</span><slot /></div></template>
