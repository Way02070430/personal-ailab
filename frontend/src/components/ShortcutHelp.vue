<script setup lang="ts">
import type { ShortcutInfo } from '../shortcuts'
import ModalShell from './ModalShell.vue'

defineProps<{ items: ShortcutInfo[] }>()
const emit = defineEmits<{ close: [] }>()
</script>

<template>
  <ModalShell title="键盘快捷键" subtitle="快速导航与操作" labelledby="shortcuts-title" size="sm" @close="emit('close')">
    <ul class="shortcut-list">
      <li v-for="item in items" :key="item.action" class="shortcut-item">
        <span>{{ item.label }}</span>
        <span class="shortcut-keys">
          <kbd v-for="key in item.keys" :key="key">{{ key }}</kbd>
        </span>
      </li>
    </ul>
  </ModalShell>
</template>
