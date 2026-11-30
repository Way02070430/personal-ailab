<script setup lang="ts">
import { Monitor, Moon, Sun } from '@lucide/vue'
import type { ThemePreference } from '../theme'

defineProps<{ modelValue: ThemePreference }>()
const emit = defineEmits<{ 'update:modelValue': [value: ThemePreference] }>()

const options: Array<{ value: ThemePreference; label: string }> = [
  { value: 'light', label: '浅色' },
  { value: 'dark', label: '深色' },
  { value: 'system', label: '系统' },
]
</script>

<template>
  <div class="theme-switch" role="radiogroup" aria-label="界面主题">
    <button
      v-for="item in options"
      :key="item.value"
      type="button"
      role="radio"
      class="theme-option"
      :class="{ active: modelValue === item.value }"
      :aria-checked="modelValue === item.value"
      @click="emit('update:modelValue', item.value)"
    >
      <Sun v-if="item.value === 'light'" :size="14" />
      <Moon v-else-if="item.value === 'dark'" :size="14" />
      <Monitor v-else :size="14" />
      <span>{{ item.label }}</span>
    </button>
  </div>
</template>
