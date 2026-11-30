import { afterEach, beforeAll, describe, expect, test, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import ChatMessageList from '../src/components/ChatMessageList.vue'
import { loadHighlighter } from '../src/markdown'
import type { Message } from '../src/api'

beforeAll(async () => {
  await loadHighlighter()
})

afterEach(() => {
  vi.useRealTimers()
  vi.restoreAllMocks()
})

describe('ChatMessageList code copy and streaming highlight deferral', () => {
  test('delegates code copy click, shows feedback for 1.8s, and reports clipboard failure', async () => {
    vi.useFakeTimers()
    const writeText = vi.fn().mockResolvedValueOnce(undefined).mockRejectedValueOnce(new Error('denied'))
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined)
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText } })

    const msg: Message = {
      id: 'm1',
      role: 'assistant',
      content: '```python\nprint("hi")\n```',
      status: 'completed',
      image_url: null,
      error: null,
      metrics: null,
      created_at: '',
    }
    const wrapper = mount(ChatMessageList, {
      props: { loading: false, messages: [msg], provider: 'local', model: null, modelName: 'Qwen3.5-9B', copied: '' },
    })

    expect(wrapper.html()).toContain('hljs-string')
    const button = wrapper.find('[data-code-copy]')
    await button.trigger('click')
    expect(writeText).toHaveBeenCalledWith('print("hi")')
    expect(button.text()).toBe('已复制')

    vi.advanceTimersByTime(1800)
    expect(button.text()).toBe('复制')

    await button.trigger('click')
    await Promise.resolve()
    expect(warn).toHaveBeenCalledOnce()
    expect(wrapper.emitted('notify')?.[0]?.[0]).toContain('复制代码失败')
    wrapper.unmount()
  })

  test('defers syntax highlighting while message is streaming', () => {
    const msg: Message = {
      id: 'm2',
      role: 'assistant',
      content: '```python\ndef f():\n    return 1\n```',
      status: 'streaming',
      image_url: null,
      error: null,
      metrics: null,
      created_at: '',
    }
    const wrapper = mount(ChatMessageList, {
      props: { loading: false, messages: [msg], provider: 'local', model: null, modelName: 'Qwen3.5-9B', copied: '' },
    })
    expect(wrapper.html()).not.toContain('hljs-keyword')
    wrapper.unmount()
  })
})
