import { describe, expect, test } from 'vitest'
import { mount } from '@vue/test-utils'
import BrandMark from '../src/components/BrandMark.vue'
import { BRAND_NAME } from '../src/brand'

describe('BrandMark', () => {
  test('renders AI Lab brand text and size class by default', () => {
    const wrapper = mount(BrandMark, { props: { size: 'lg' } })
    expect(wrapper.text()).toBe(BRAND_NAME)
    expect(wrapper.classes()).toContain('brand-mark--lg')
  })

  test('omits text and exposes accessible label when withText is false', () => {
    const wrapper = mount(BrandMark, { props: { size: 'sm', withText: false } })
    expect(wrapper.text()).toBe('')
    expect(wrapper.attributes('aria-label')).toBe(BRAND_NAME)
  })
})
