import { describe, expect, test } from 'vitest'
import { mount } from '@vue/test-utils'
import UserMenu from '../src/components/UserMenu.vue'
import type { User } from '../src/api'

const admin: User = { id: '1', username: 'admin', role: 'admin', disabled: false, must_change_password: false }
const member: User = { id: '2', username: 'alice', role: 'member', disabled: false, must_change_password: false }

describe('UserMenu and ThemeSwitch', () => {
  test('shows admin account management only for admin and emits menu actions', async () => {
    const wrapper = mount(UserMenu, { props: { user: admin, theme: 'system' } })
    await wrapper.find('.user-menu-trigger').trigger('click')
    expect(wrapper.text()).toContain('账号管理')

    const items = wrapper.findAll('[role="menuitem"]')
    await items[0].trigger('click')
    expect(wrapper.emitted('open-accounts')).toHaveLength(1)

    await wrapper.find('.user-menu-trigger').trigger('click')
    await wrapper.findAll('[role="menuitem"]')[1].trigger('click')
    expect(wrapper.emitted('open-shortcuts')).toHaveLength(1)
    wrapper.unmount()
  })

  test('hides admin entry for member, switches theme via radiogroup, and closes on Escape', async () => {
    const wrapper = mount(UserMenu, { props: { user: member, theme: 'dark' } })
    await wrapper.find('.user-menu-trigger').trigger('click')
    expect(wrapper.text()).not.toContain('账号管理')

    const radios = wrapper.findAll('[role="radio"]')
    expect(radios).toHaveLength(3)
    expect(radios[1].attributes('aria-checked')).toBe('true')
    await radios[0].trigger('click')
    expect(wrapper.emitted('update:theme')?.[0]).toEqual(['light'])

    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await wrapper.vm.$nextTick()
    expect(wrapper.find('.user-popover').exists()).toBe(false)
    wrapper.unmount()
  })
})
