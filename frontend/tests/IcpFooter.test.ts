import { describe, expect, test } from 'vitest'
import { mount } from '@vue/test-utils'
import IcpFooter from '../src/components/IcpFooter.vue'
import { ICP_FILING_NUMBER, ICP_FILING_URL } from '../src/brand'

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
})
