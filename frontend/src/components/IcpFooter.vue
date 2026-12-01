<script setup lang="ts">
import { ICP_FILING_NUMBER, ICP_FILING_URL } from '../brand'

withDefaults(
  defineProps<{
    variant?: 'auth' | 'sidebar'
  }>(),
  {
    variant: 'auth',
  },
)
</script>

<template>
  <footer class="icp-footer" :class="`icp-footer--${variant}`" aria-label="网站备案信息">
    <a class="icp-footer__link" :href="ICP_FILING_URL" target="_blank" rel="noopener noreferrer">
      {{ ICP_FILING_NUMBER }}
    </a>
  </footer>
</template>
