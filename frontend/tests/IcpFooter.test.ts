import { afterEach, describe, expect, test, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import AuthGate from '../src/AuthGate.vue'
import ChatSidebar from '../src/components/ChatSidebar.vue'
import IcpFooter from '../src/components/IcpFooter.vue'
import { ICP_FILING_NUMBER, ICP_FILING_URL } from '../src/brand'

afterEach(() => {
  vi.restoreAllMocks()
})

describe('IcpFooter (FR-8.1, AC-13)', () => {
  test('exports exact ICP filing number and MIIT link constants', () => {
    expect(ICP_FILING_NUMBER).toBe('湘ICP备2026059213号')
    expect(ICP_FILING_URL).toBe('https://beian.miit.gov.cn/')
  })

  test('renders external MIIT link with security rel attributes and default auth variant', () => {
    const wrapper = mount(IcpFooter)
    expect(wrapper.element.tagName).toBe('FOOTER')
    expect(wrapper.classes()).toContain('icp-footer')
    expect(wrapper.classes()).toContain('icp-footer--auth')

    const link = wrapper.get('a')
    expect(link.text()).toBe('湘ICP备2026059213号')
    expect(link.attributes('href')).toBe('https://beian.miit.gov.cn/')
    expect(link.attributes('target')).toBe('_blank')
    expect(link.attributes('rel')).toBe('noopener noreferrer')
  })

  test('supports sidebar variant class', () => {
    const wrapper = mount(IcpFooter, { props: { variant: 'sidebar' } })
    expect(wrapper.classes()).toContain('icp-footer--sidebar')
  })

  test('renders ICP filing footer at bottom of unauthenticated sign-in page (AuthGate)', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ user: null, setup_required: false }), { status: 200 }),
    )
    const wrapper = mount(AuthGate)
    await flushPromises()

    const footer = wrapper.get('footer.icp-footer.icp-footer--auth')
    const link = footer.get('a')
    expect(link.text()).toBe('湘ICP备2026059213号')
    expect(link.attributes('href')).toBe('https://beian.miit.gov.cn/')
    expect(link.attributes('target')).toBe('_blank')
    expect(link.attributes('rel')).toBe('noopener noreferrer')
    wrapper.unmount()
  })

  test('renders ICP filing footer at bottom of authenticated sidebar (ChatSidebar)', () => {
    const wrapper = mount(ChatSidebar, {
      props: {
        open: true,
        user: { id: 'u1', username: 'admin', role: 'admin', disabled: false, must_change_password: false },
        conversations: [],
        groups: [],
        selected: null,
        search: '',
        provider: 'local',
        model: null,
        modelName: 'Qwen3.5-9B',
        statusText: '本地模型已就绪',
        theme: 'system',
      },
    })

    const footer = wrapper.get('footer.icp-footer.icp-footer--sidebar')
    const link = footer.get('a')
    expect(link.text()).toBe('湘ICP备2026059213号')
    expect(link.attributes('href')).toBe('https://beian.miit.gov.cn/')
    expect(link.attributes('target')).toBe('_blank')
    expect(link.attributes('rel')).toBe('noopener noreferrer')
    wrapper.unmount()
  })
})
