import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import App from '../src/App.vue'
import type { User } from '../src/api'

const adminUser: User = {
  id: 'u1',
  username: 'admin',
  role: 'admin',
  disabled: false,
  must_change_password: false,
}

function mockInitialFetches() {
  return vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
    const url = String(input)
    if (url.endsWith('/api/conversations')) {
      return new Response(
        JSON.stringify([
          { id: 'c1', provider: 'local', title: '测试会话', created_at: '2026-11-30T00:00:00Z', updated_at: '2026-11-30T00:00:00Z' },
        ]),
        { status: 200 },
      )
    }
    if (url.includes('/api/status')) {
      return new Response(
        JSON.stringify({
          provider: 'local',
          ready: true,
          online: true,
          name: 'Qwen3.5-9B',
          model_id: 'qwen3.5-9b',
          quantization: 'Q4_K_M',
          context_size: 32768,
          image_input: true,
          mode: '标准模式',
          active_requests: 0,
          default_output_tokens: 12288,
          max_output_tokens: 16384,
        }),
        { status: 200 },
      )
    }
    if (url.endsWith('/api/cloud')) {
      return new Response(
        JSON.stringify({
          base_url: '',
          model_id: '',
          name: '云端模型',
          context_size: 32768,
          default_output_tokens: 4096,
          max_output_tokens: 16384,
          image_input: false,
          include_usage: true,
          thinking_mode: 'default',
        }),
        { status: 200 },
      )
    }
    return new Response(JSON.stringify([]), { status: 200 })
  })
}

beforeEach(() => {
  localStorage.clear()
  document.documentElement.removeAttribute('data-theme')
  document.body.style.overflow = ''
})

afterEach(() => {
  vi.restoreAllMocks()
})

describe('App.vue', () => {
  test('fetches conversations and model status on mount and renders children', async () => {
    const fetchMock = mockInitialFetches()
    const wrapper = mount(App, { props: { user: adminUser } })
    await flushPromises()

    expect(fetchMock).toHaveBeenCalled()
    expect(wrapper.text()).toContain('测试会话')
    expect(wrapper.text()).toContain('本地模型已就绪')
    wrapper.unmount()
  })

  test('closes open modal when Escape key is pressed', async () => {
    mockInitialFetches()
    const wrapper = mount(App, { props: { user: adminUser } })
    await flushPromises()

    await wrapper.find('.sidebar-model').trigger('click')
    await flushPromises()
    expect(wrapper.find('[role="dialog"]').exists()).toBe(true)

    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await flushPromises()
    expect(wrapper.find('[role="dialog"]').exists()).toBe(false)
    wrapper.unmount()
  })

  test('forwards password and logout actions via UserMenu and fills starter prompt', async () => {
    mockInitialFetches()
    const wrapper = mount(App, { props: { user: adminUser } })
    await flushPromises()

    await wrapper.find('.starter-card').trigger('click')
    const textarea = wrapper.find('textarea').element as HTMLTextAreaElement
    expect(textarea.value).toContain('解释下面这段代码')

    await wrapper.find('.user-menu-trigger').trigger('click')
    await wrapper.findAll('[role="menuitem"]')[2].trigger('click')
    await wrapper.find('.user-menu-trigger').trigger('click')
    await wrapper.findAll('[role="menuitem"]')[3].trigger('click')
    expect(wrapper.emitted('password')).toHaveLength(1)
    expect(wrapper.emitted('logout')).toHaveLength(1)
    wrapper.unmount()
  })

  test('switches theme from UserMenu and supports global shortcuts', async () => {
    mockInitialFetches()
    const wrapper = mount(App, { attachTo: document.body, props: { user: adminUser } })
    await flushPromises()

    await wrapper.find('.user-menu-trigger').trigger('click')
    await wrapper.findAll('[role="radio"]')[1].trigger('click')
    expect(document.documentElement.getAttribute('data-theme')).toBe('dark')

    document.dispatchEvent(new KeyboardEvent('keydown', { key: '/', ctrlKey: true, cancelable: true }))
    await flushPromises()
    expect(wrapper.text()).toContain('键盘快捷键')

    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await flushPromises()
    expect(wrapper.find('[role="dialog"]').exists()).toBe(false)

    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'k', ctrlKey: true, cancelable: true }))
    await flushPromises()
    expect(document.activeElement).toBe(wrapper.find('.search-box input').element)
    wrapper.unmount()
  })

  test('locks body scroll when mobile drawer opens and restores on close', async () => {
    mockInitialFetches()
    Object.defineProperty(window, 'innerWidth', { configurable: true, value: 480 })
    const wrapper = mount(App, { props: { user: adminUser } })
    await flushPromises()

    await wrapper.find('.sidebar-toggle').trigger('click')
    await flushPromises()
    expect(document.body.style.overflow).toBe('hidden')

    await wrapper.find('.mobile-scrim').trigger('click')
    await flushPromises()
    expect(document.body.style.overflow).toBe('')
    wrapper.unmount()
    Object.defineProperty(window, 'innerWidth', { configurable: true, value: 1280 })
  })

  test('unlocks body scroll when viewport widens past 760px while drawer is open', async () => {
    mockInitialFetches()
    Object.defineProperty(window, 'innerWidth', { configurable: true, value: 480 })
    const wrapper = mount(App, { props: { user: adminUser } })
    await flushPromises()

    await wrapper.find('.sidebar-toggle').trigger('click')
    await flushPromises()
    expect(document.body.style.overflow).toBe('hidden')

    Object.defineProperty(window, 'innerWidth', { configurable: true, value: 1024 })
    window.dispatchEvent(new Event('resize'))
    await flushPromises()
    expect(document.body.style.overflow).toBe('')

    wrapper.unmount()
    Object.defineProperty(window, 'innerWidth', { configurable: true, value: 1280 })
  })

  test('prevents default browser navigation when dropping files outside composer', async () => {
    mockInitialFetches()
    const wrapper = mount(App, { props: { user: adminUser } })
    await flushPromises()

    const dropEvent = new Event('drop', { cancelable: true }) as DragEvent
    Object.defineProperty(dropEvent, 'dataTransfer', { value: { types: ['Files'] } })
    window.dispatchEvent(dropEvent)
    expect(dropEvent.defaultPrevented).toBe(true)

    const dragOverEvent = new Event('dragover', { cancelable: true }) as DragEvent
    Object.defineProperty(dragOverEvent, 'dataTransfer', { value: { types: ['Files'] } })
    window.dispatchEvent(dragOverEvent)
    expect(dragOverEvent.defaultPrevented).toBe(true)

    wrapper.unmount()
  })
})
