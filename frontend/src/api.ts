export interface User {
  id: string
  username: string
  role: 'admin' | 'member'
  disabled: boolean
  must_change_password: boolean
}

export interface Metrics {
  elapsed_ms: number
  first_token_ms: number | null
  tokens_per_second: number | null
  output_tokens: number | null
  input_tokens: number | null
  finish_reason?: string | null
  response_source?: 'runtime' | 'model'
  provider?: Provider
  model_id?: string
  model_name?: string
}

export interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  status: 'completed' | 'streaming' | 'stopped' | 'error'
  image_url: string | null
  error: string | null
  metrics: Metrics | null
  created_at: string
}

export interface Conversation {
  provider: Provider
  model_id?: string
  id: string
  title: string
  created_at: string
  updated_at: string
  message_count?: number
  preview?: string
  messages?: Message[]
}

export interface ModelStatus {
  provider: Provider
  ready: boolean
  key_set?: boolean
  connection?: { ok: boolean; message: string } | null
  online: boolean
  name: string
  model_id: string
  quantization: string
  context_size: number
  image_input: boolean
  mode: string
  active_requests: number
  default_output_tokens: number
  max_output_tokens: number
}

export type Provider = 'local' | 'cloud'
export interface CloudConfig {
  credential_command?: string
  credential_location?: string
  base_url: string
  model_id: string
  name: string
  context_size: number
  default_output_tokens: number
  max_output_tokens: number
  image_input: boolean
  include_usage: boolean
  thinking_mode: 'default' | 'disabled' | 'enabled'
  key_set?: boolean
  ready?: boolean
  connection?: { ok: boolean; message: string } | null
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`/api${path}`, { ...options, credentials: 'same-origin', headers: { 'Content-Type': 'application/json', ...options.headers } })
  if (!response.ok) {
    if (response.status === 401 && !path.startsWith('/auth/')) window.dispatchEvent(new Event('qwen-session-expired'))
    const data = await response.json().catch(() => ({}))
    const detail = Array.isArray(data.detail) ? data.detail.map((item: { msg?: string }) => item.msg?.replace(/^Value error, /, '')).filter(Boolean).join('；') : data.detail
    throw new Error(typeof detail === 'string' ? detail : `请求失败（${response.status}）`)
  }
  return response.status === 204 ? undefined as T : response.json()
}

export async function streamMessage(
  id: string,
  payload: { content: string; image: string | null; max_tokens: number },
  signal: AbortSignal,
  onEvent: (name: string, data: any) => void,
) {
  const response = await fetch(`/api/conversations/${id}/messages`, {
    method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload), signal,
  })
  if (!response.ok) {
    if (response.status === 401) window.dispatchEvent(new Event('qwen-session-expired'))
    const data = await response.json().catch(() => ({}))
    throw new Error(typeof data.detail === 'string' ? data.detail : `请求失败（${response.status}）`)
  }
  if (!response.body) throw new Error('浏览器无法读取流式响应。')
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  let finished = false
  while (true) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, '\n')
    let boundary: number
    while ((boundary = buffer.indexOf('\n\n')) !== -1) {
      const block = buffer.slice(0, boundary)
      buffer = buffer.slice(boundary + 2)
      const name = block.split('\n').find(line => line.startsWith('event: '))?.slice(7)
      const data = block.split('\n').filter(line => line.startsWith('data: ')).map(line => line.slice(6)).join('\n')
      if (name && data) {
        onEvent(name, JSON.parse(data))
        if (name === 'done' || name === 'error') finished = true
      }
    }
  }
  if (!finished && !signal.aborted) throw new Error('连接中断，已收到的内容会保留在历史对话中。')
}
