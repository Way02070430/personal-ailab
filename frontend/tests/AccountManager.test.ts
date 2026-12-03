import { afterEach, describe, expect, test, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import AccountManager from '../src/AccountManager.vue'

afterEach(() => {
  vi.restoreAllMocks()
})

const sampleUsers = [
  { id: 'u1', username: 'admin', role: 'admin', disabled: false, must_change_password: false, source: 'admin' },
  { id: 'u2', username: 'invited', role: 'member', disabled: false, must_change_password: true, source: 'admin' },
  { id: 'u3', username: 'guest1', role: 'member', disabled: false, must_change_password: false, source: 'self' },
]

describe('AccountManager registration controls (FR-10, AC-22)', () => {
  test('loads registration quota, shows account sources, and saves updated settings', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      if (url === '/api/admin/users' && (!init?.method || init.method === 'GET')) {
        return new Response(JSON.stringify(sampleUsers), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        })
      }
      if (url === '/api/admin/registration' && (!init?.method || init.method === 'GET')) {
        return new Response(
          JSON.stringify({ enabled: true, quota: 10, used: 3, remaining: 7, open: true }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        )
      }
      if (url === '/api/admin/registration' && init?.method === 'PUT') {
        const body = JSON.parse(String(init.body)) as { enabled: boolean; quota: number }
        return new Response(
          JSON.stringify({
            enabled: body.enabled,
            quota: body.quota,
            used: 3,
            remaining: Math.max(0, body.quota - 3),
            open: body.enabled && body.quota > 3,
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        )
      }
      throw new Error(`Unexpected fetch: ${url} ${init?.method ?? 'GET'}`)
    })

    const wrapper = mount(AccountManager, { global: { stubs: { Teleport: true } } })
    await flushPromises()

    expect(wrapper.get('.registration-badge').text()).toBe('开放中')
    expect(wrapper.get('.registration-panel__stats').text()).toContain('3 / 10')
    expect(wrapper.get('.registration-panel__stats').text()).toContain('剩余 7')

    const listText = wrapper.get('.account-list').text()
    expect(listText).toContain('管理员')
    expect(listText).toContain('自助注册')
    expect(listText).toContain('管理员创建')

    const checkbox = wrapper.get('.registration-panel__toggle input[type="checkbox"]')
    const quotaInput = wrapper.get('.registration-panel__quota input[type="number"]')
    await checkbox.setValue(false)
    await quotaInput.setValue('20')
    await wrapper.get('.registration-panel form').trigger('submit')
    await flushPromises()

    expect(fetchMock).toHaveBeenCalledWith(
      '/api/admin/registration',
      expect.objectContaining({
        method: 'PUT',
        body: JSON.stringify({ enabled: false, quota: 20 }),
      }),
    )
    expect(wrapper.get('.registration-badge').text()).toBe('已关闭')
    expect(wrapper.get('.registration-panel__stats').text()).toContain('3 / 20')
    wrapper.unmount()
  })

  test('displays full badge when enabled but remaining quota is zero', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url === '/api/admin/users') {
        return new Response(JSON.stringify(sampleUsers), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        })
      }
      if (url === '/api/admin/registration') {
        return new Response(
          JSON.stringify({ enabled: true, quota: 10, used: 10, remaining: 0, open: false }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        )
      }
      throw new Error(`Unexpected fetch: ${url}`)
    })

    const wrapper = mount(AccountManager, { global: { stubs: { Teleport: true } } })
    await flushPromises()

    expect(wrapper.get('.registration-badge').text()).toBe('名额已满')
    wrapper.unmount()
  })
})
