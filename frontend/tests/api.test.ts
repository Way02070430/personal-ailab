import { afterEach, describe, expect, test, vi } from 'vitest'
import { api, consumeSseBuffer, readErrorDetail, streamMessage } from '../src/api'
import type { SseEvent } from '../src/api'

afterEach(() => {
  vi.restoreAllMocks()
})

describe('readErrorDetail', () => {
  test('formats validation detail arrays and strips Value error prefix', async () => {
    const response = new Response(
      JSON.stringify({ detail: [{ msg: 'Value error, 端口无效。' }, { msg: '必填项' }] }),
      { status: 422, headers: { 'Content-Type': 'application/json' } },
    )
    expect(await readErrorDetail(response)).toBe('端口无效。；必填项')
  })

  test('warns and falls back when error body is malformed JSON', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined)
    const response = new Response('{broken', { status: 500, headers: { 'Content-Type': 'application/json' } })
    expect(await readErrorDetail(response)).toBe('请求失败（500）')
    expect(warn).toHaveBeenCalledOnce()
  })

  test('falls back cleanly for non-JSON error pages', async () => {
    const response = new Response('Bad Gateway', { status: 502, headers: { 'Content-Type': 'text/plain' } })
    expect(await readErrorDetail(response)).toBe('请求失败（502）')
  })
})

describe('api()', () => {
  test('returns JSON body and handles 204 No Content', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(new Response(JSON.stringify({ status: 'ok' }), { status: 200 }))
      .mockResolvedValueOnce(new Response(null, { status: 204 }))

    expect(await api<{ status: string }>('/health')).toEqual({ status: 'ok' })
    expect(await api<void>('/conversations/1', { method: 'DELETE' })).toBeUndefined()
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })

  test('dispatches qwen-session-expired on 401 outside /auth/', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: '请先登录。' }), {
        status: 401,
        headers: { 'Content-Type': 'application/json' },
      }),
    )
    const listener = vi.fn()
    window.addEventListener('qwen-session-expired', listener)
    await expect(api('/conversations')).rejects.toThrow('请先登录。')
    expect(listener).toHaveBeenCalledOnce()
    window.removeEventListener('qwen-session-expired', listener)
  })
})

describe('consumeSseBuffer & streamMessage', () => {
  test('parses multi-block SSE frames and preserves incomplete tail', () => {
    const events: SseEvent[] = []
    const step1 = consumeSseBuffer('event: token\ndata: {"delta":"你"}\n\nevent: tok', (ev) => events.push(ev))
    expect(step1.finished).toBe(false)
    expect(step1.rest).toBe('event: tok')

    const step2 = consumeSseBuffer(
      step1.rest + 'en\ndata: {"delta":"好"}\n\nevent: done\ndata: {"message":{"id":"m1"},"detail":null}\n\n',
      (ev) => events.push(ev),
    )
    expect(step2.finished).toBe(true)
    expect(events.map((ev) => ev.name)).toEqual(['token', 'token', 'done'])
  })

  test('normalizes CRLF chunks and errors on premature disconnect', async () => {
    const encoder = new TextEncoder()
    const stream = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(encoder.encode('event: token\r\ndata: {"delta":"hi"}\r\n\r\n'))
        controller.close()
      },
    })
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(new Response(stream, { status: 200 }))
    const received: SseEvent[] = []
    await expect(
      streamMessage('c1', { content: 'hi', image: null, max_tokens: 1024 }, new AbortController().signal, (ev) => received.push(ev)),
    ).rejects.toThrow('连接中断')
    expect(received).toHaveLength(1)
  })
})
