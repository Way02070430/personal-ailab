import { afterEach, describe, expect, test, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ProviderSettings from '../src/ProviderSettings.vue'

function mockProviderEndpoints(cloudOverrides: Record<string, unknown> = {}) {
  return vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
    const url = String(input)
    if (url.endsWith('/api/cloud') && (!init?.method || init.method === 'GET')) {
      return new Response(
        JSON.stringify({
          base_url: 'https://api.deepseek.com',
          model_id: 'deepseek-flash',
          name: 'DeepSeek Flash',
          context_size: 1048576,
          default_output_tokens: null,
          max_output_tokens: null,
          image_input: true,
          include_usage: true,
          thinking_mode: 'default',
          key_set: true,
          ready: true,
          connection: null,
          ...cloudOverrides,
        }),
        { status: 200 },
      )
    }
    if (url.endsWith('/api/cloud') && init?.method === 'PUT') {
      return new Response(String(init.body), { status: 200 })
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
          default_output_tokens: null,
          max_output_tokens: null,
        }),
        { status: 200 },
      )
    }
    return new Response(JSON.stringify({}), { status: 200 })
  })
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('ProviderSettings.vue', () => {
  test('offers unlimited output option by default and emits null or numeric limit', async () => {
    mockProviderEndpoints()
    const wrapper = mount(ProviderSettings, {
      props: { provider: 'cloud', outputLimit: null, admin: true },
    })
    await flushPromises()

    const select = wrapper.find('#response-limit')
    expect((select.element as HTMLSelectElement).value).toBe('')
    expect(select.text()).toContain('不限（模型默认）')

    await select.setValue('4096')
    await select.setValue('')
    expect(wrapper.emitted('limit')).toEqual([[4096], [null]])
    wrapper.unmount()
  })

  test('admin can save blank cloud output limits as null', async () => {
    const fetchMock = mockProviderEndpoints({ default_output_tokens: 2048, max_output_tokens: 16384 })
    const wrapper = mount(ProviderSettings, {
      props: { provider: 'cloud', outputLimit: null, admin: true },
    })
    await flushPromises()

    const numberInputs = wrapper.findAll('input[type="number"]')
    await numberInputs[1].setValue('')
    await numberInputs[2].setValue('')
    await wrapper.find('form.cloud-form').trigger('submit')
    await flushPromises()

    const putCall = fetchMock.mock.calls.find(([, init]) => init?.method === 'PUT')
    expect(putCall).toBeDefined()
    const sent = JSON.parse(String(putCall![1]?.body))
    expect(sent.max_output_tokens).toBeNull()
    expect(sent.default_output_tokens).toBeNull()
    wrapper.unmount()
  })

  test('non-admin view shows unlimited label when cloud max_output_tokens is null', async () => {
    mockProviderEndpoints()
    const wrapper = mount(ProviderSettings, {
      props: { provider: 'cloud', outputLimit: null, admin: false },
    })
    await flushPromises()

    expect(wrapper.text()).toContain('不限（服务商默认）')
    wrapper.unmount()
  })
})
