export interface User {
  id: string
  username: string
  role: 'admin' | 'member'
  disabled: boolean
  must_change_password: boolean
  source?: 'admin' | 'self'
}

export interface AuthMeResponse {
  user: User | null
  setup_required: boolean
  registration_open?: boolean
}

export interface RegistrationStatus {
  enabled: boolean
  quota: number
  used: number
  remaining: number
  open: boolean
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
  default_output_tokens: number | null
  max_output_tokens: number | null
}

export type Provider = 'local' | 'cloud'

export interface CloudConfig {
  credential_command?: string
  credential_location?: string
  base_url: string
  model_id: string
  name: string
  context_size: number
  default_output_tokens: number | null
  max_output_tokens: number | null
  image_input: boolean
  include_usage: boolean
  thinking_mode: 'default' | 'disabled' | 'enabled'
  key_set?: boolean
  ready?: boolean
  connection?: { ok: boolean; message: string } | null
}

export type SseEvent =
  | { name: 'meta'; data: { conversation: Conversation; user_id: string; assistant_id: string } }
  | { name: 'token'; data: { delta: string } }
  | { name: 'done'; data: { message: Message; detail: string | null } }
  | { name: 'error'; data: { message: Message; detail: string | null } }

interface ErrorPayload {
  detail?: string | Array<{ msg?: string }>
}

export async function readErrorDetail(response: Response): Promise<string> {
  const fallback = `请求失败（${response.status}）`
  const contentType = response.headers.get('content-type') || ''
  if (!contentType.toLowerCase().includes('application/json')) return fallback
  try {
    const data = (await response.json()) as ErrorPayload
    if (Array.isArray(data.detail)) {
      const joined = data.detail
        .map((item) => item.msg?.replace(/^Value error, /, ''))
        .filter(Boolean)
        .join('；')
      return joined || fallback
    }
    return typeof data.detail === 'string' && data.detail ? data.detail : fallback
  } catch (error) {
    console.warn('Failed to parse JSON error payload:', error)
    return fallback
  }
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`/api${path}`, {
    ...options,
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', ...options.headers },
  })
  if (!response.ok) {
    if (response.status === 401 && !path.startsWith('/auth/')) {
      window.dispatchEvent(new Event('qwen-session-expired'))
    }
    throw new Error(await readErrorDetail(response))
  }
  return response.status === 204 ? (undefined as T) : ((await response.json()) as T)
}

export function consumeSseBuffer(
  buffer: string,
  onEvent: (event: SseEvent) => void,
): { rest: string; finished: boolean } {
  let rest = buffer
  let finished = false
  let boundary: number
  while ((boundary = rest.indexOf('\n\n')) !== -1) {
    const block = rest.slice(0, boundary)
    rest = rest.slice(boundary + 2)
    const lines = block.split('\n')
    const name = lines.find((line) => line.startsWith('event: '))?.slice(7)
    const rawData = lines
      .filter((line) => line.startsWith('data: '))
      .map((line) => line.slice(6))
      .join('\n')
    if (name && rawData && (name === 'meta' || name === 'token' || name === 'done' || name === 'error')) {
      onEvent({ name, data: JSON.parse(rawData) } as SseEvent)
      if (name === 'done' || name === 'error') finished = true
    }
  }
  return { rest, finished }
}

export async function streamMessage(
  id: string,
  payload: { content: string; image: string | null; max_tokens: number | null },
  signal: AbortSignal,
  onEvent: (event: SseEvent) => void,
): Promise<void> {
  const body =
    payload.max_tokens === null
      ? { content: payload.content, image: payload.image }
      : payload
  const response = await fetch(`/api/conversations/${id}/messages`, {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal,
  })
  if (!response.ok) {
    if (response.status === 401) window.dispatchEvent(new Event('qwen-session-expired'))
    throw new Error(await readErrorDetail(response))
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
    const parsed = consumeSseBuffer(buffer, onEvent)
    buffer = parsed.rest
    if (parsed.finished) finished = true
  }
  if (!finished && !signal.aborted) {
    throw new Error('连接中断，已收到的内容会保留在历史对话中。')
  }
}
