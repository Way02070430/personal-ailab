<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { X } from '@lucide/vue'

withDefaults(
  defineProps<{
    title: string
    subtitle?: string
    labelledby?: string
    size?: 'sm' | 'md' | 'lg'
    closeLabel?: string
  }>(),
  {
    subtitle: '',
    labelledby: 'modal-title',
    size: 'md',
    closeLabel: '关闭窗口',
  },
)

const emit = defineEmits<{ close: [] }>()
const panel = ref<HTMLElement>()
let previousFocus: HTMLElement | null = null

onMounted(async () => {
  previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null
  await nextTick()
  const focusable = panel.value?.querySelector<HTMLElement>(
    'input:not([disabled]), select:not([disabled]), textarea:not([disabled]), button:not([disabled])',
  )
  focusable?.focus()
})

onBeforeUnmount(() => {
  previousFocus?.focus()
})
</script>

<template>
  <div class="modal-overlay" @click.self="emit('close')">
    <section
      ref="panel"
      class="modal-panel"
      :class="`modal-panel--${size}`"
      role="dialog"
      aria-modal="true"
      :aria-labelledby="labelledby"
    >
      <header class="modal-header">
        <div>
          <h2 :id="labelledby">{{ title }}</h2>
          <p v-if="subtitle" class="modal-subtitle">{{ subtitle }}</p>
        </div>
        <button type="button" class="icon-button" :aria-label="closeLabel" @click="emit('close')">
          <X :size="20" />
        </button>
      </header>
      <div class="modal-body">
        <slot />
      </div>
      <footer v-if="$slots.footer" class="modal-footer">
        <slot name="footer" />
      </footer>
    </section>
  </div>
</template>
