import { describe, expect, test } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ModalShell from '../src/components/ModalShell.vue'

describe('ModalShell', () => {
  test('exposes dialog accessibility attributes, manages focus, and handles overlay/close clicks', async () => {
    const trigger = document.createElement('button')
    document.body.appendChild(trigger)
    trigger.focus()

    const wrapper = mount(ModalShell, {
      attachTo: document.body,
      props: { title: '测试弹窗', labelledby: 'demo-title' },
      slots: {
        default: '<input class="first-field" />',
        footer: '<button class="ok-btn">确定</button>',
      },
    })
    await flushPromises()

    const dialog = wrapper.find('[role="dialog"]')
    expect(dialog.attributes('aria-modal')).toBe('true')
    expect(dialog.attributes('aria-labelledby')).toBe('demo-title')
    expect(wrapper.find('.ok-btn').exists()).toBe(true)

    await dialog.trigger('click')
    expect(wrapper.emitted('close')).toBeUndefined()

    await wrapper.find('.modal-overlay').trigger('click')
    expect(wrapper.emitted('close')).toHaveLength(1)

    await wrapper.find('.modal-header .icon-button').trigger('click')
    expect(wrapper.emitted('close')).toHaveLength(2)

    wrapper.unmount()
    expect(document.activeElement).toBe(trigger)
    trigger.remove()
  })
})
