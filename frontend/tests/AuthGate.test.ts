import { afterEach, describe, expect, test, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import AuthGate from '../src/AuthGate.vue'

const AppStub = {
  props: ['user'],
  template: '<div data-testid="app-stub">{{ user.username }}</div>',
}

afterEach(() => {
  vi.restoreAllMocks()
  localStorage.clear()
})

describe('AuthGate self-registration (FR-10, AC-22)', () => {
  test('shows register toggle when open, hides quota numbers, validates password match, and logs in directly', async () => {
    localStorage.setItem('qwen-conversation', 'stale-id')
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url === '/api/auth/me') {
        return new Response(
          JSON.stringify({ user: null, setup_required: false, registration_open: true }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        )
      }
      if (url === '/api/auth/register') {
        return new Response(
          JSON.stringify({
            user: {
              id: 'u-new',
              username: 'interviewer',
              role: 'member',
              disabled: false,
              must_change_password: false,
              source: 'self',
            },
          }),
          { status: 201, headers: { 'Content-Type': 'application/json' } },
        )
      }
      throw new Error(`Unexpected fetch: ${url}`)
    })

    const wrapper = mount(AuthGate, { global: { stubs: { App: AppStub } } })
    await flushPromises()

    const registerTab = wrapper.get('button[data-mode="register"]')
    expect(wrapper.text()).not.toContain('剩余')
    expect(wrapper.text()).not.toContain('10')

    await registerTab.trigger('click')
    const inputs = wrapper.findAll('input')
    await inputs[0].setValue('interviewer')
    await inputs[1].setValue('valid-pass-1234')
    await inputs[2].setValue('mismatch-pass-12')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(wrapper.get('[role="alert"]').text()).toContain('不一致')
    expect(fetchMock).toHaveBeenCalledTimes(1)

    await inputs[2].setValue('valid-pass-1234')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(fetchMock).toHaveBeenCalledWith(
      '/api/auth/register',
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ username: 'interviewer', password: 'valid-pass-1234' }),
      }),
    )
    expect(localStorage.getItem('qwen-conversation')).toBeNull()
    expect(wrapper.get('[data-testid="app-stub"]').text()).toBe('interviewer')
    wrapper.unmount()
  })

  test('hides registration controls when registration_open is false', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(
        JSON.stringify({ user: null, setup_required: false, registration_open: false }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      ),
    )

    const wrapper = mount(AuthGate, { global: { stubs: { App: AppStub } } })
    await flushPromises()

    expect(wrapper.find('button[data-mode="register"]').exists()).toBe(false)
    wrapper.unmount()
  })

  test('refreshes registration_open and falls back to login view when quota fills mid-session', async () => {
    let meCalls = 0
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url === '/api/auth/me') {
        meCalls += 1
        return new Response(
          JSON.stringify({ user: null, setup_required: false, registration_open: meCalls === 1 }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        )
      }
      if (url === '/api/auth/register') {
        return new Response(
          JSON.stringify({ detail: '新用户注册名额已满。' }),
          { status: 403, headers: { 'Content-Type': 'application/json' } },
        )
      }
      throw new Error(`Unexpected fetch: ${url}`)
    })

    const wrapper = mount(AuthGate, { global: { stubs: { App: AppStub } } })
    await flushPromises()

    await wrapper.get('button[data-mode="register"]').trigger('click')
    const inputs = wrapper.findAll('input')
    await inputs[0].setValue('lateuser')
    await inputs[1].setValue('valid-pass-1234')
    await inputs[2].setValue('valid-pass-1234')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(wrapper.get('[role="alert"]').text()).toBe('新用户注册名额已满。')
    expect(wrapper.find('button[data-mode="register"]').exists()).toBe(false)
    wrapper.unmount()
  })
})
