<script setup lang="ts">
import { BRAND_NAME } from '../brand'

withDefaults(
  defineProps<{
    size?: 'sm' | 'md' | 'lg'
    withText?: boolean
  }>(),
  {
    size: 'md',
    withText: true,
  },
)
</script>

<template>
  <span
    class="brand-mark"
    :class="`brand-mark--${size}`"
    :aria-label="withText ? undefined : BRAND_NAME"
    :role="withText ? undefined : 'img'"
  >
    <span class="brand-emblem" aria-hidden="true">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <path d="M12 3L4 19h4.2l1.6-3.4h4.4L15.8 19H20L12 3z" />
        <circle cx="12" cy="11.8" r="1.4" fill="currentColor" stroke="none" />
      </svg>
    </span>
    <span v-if="withText" class="brand-wordmark">{{ BRAND_NAME }}</span>
  </span>
</template>
