<script setup lang="ts">
defineProps<{ title: string; message: string; confirmText?: string }>()
const emit = defineEmits<{ confirm: []; cancel: [] }>()
</script>
<template>
  <div class="modal-backdrop" @click.self="emit('cancel')"><div class="modal-card">
    <h3>{{ title }}</h3><p>{{ message }}</p>
    <div class="modal-actions"><button class="btn btn-ghost" @click="emit('cancel')">取消</button><button class="btn btn-danger" @click="emit('confirm')">{{ confirmText || '确认' }}</button></div>
  </div></div>
</template>
