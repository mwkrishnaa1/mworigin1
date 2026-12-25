const BASE = (import.meta.env.VITE_API_URL as string | undefined) ?? '/api/v1'
let csrfToken: string | null = null

export class ApiError extends Error {
  status: number
  code: string
  details?: unknown

  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message)
    this.status = status
    this.code = code
    this.details = details
  }
}

function readCookie(name: string): string | null {
  const match = document.cookie.match(new RegExp('(?:^|; )' + name.replace(/[.$?*|{}()[\]\\/+^]/g, '\\$&') + '=([^;]*)'))
  return match ? decodeURIComponent(match[1]) : null
}

function formatValidationDetails(details: unknown): string | undefined {
  if (!Array.isArray(details)) return undefined

  const messages = details.flatMap((item) => {
    if (!item || typeof item !== 'object') return []
    const error = item as { loc?: unknown; msg?: unknown }
    if (typeof error.msg !== 'string') return []
    const location = Array.isArray(error.loc)
      ? error.loc
        .filter((part) => typeof part === 'string' || typeof part === 'number')
        .filter((part) => !['body', 'query', 'path', 'header', 'cookie'].includes(String(part)))
        .map(String)
        .join('.')
      : ''
    return [`${location ? `${location}: ` : ''}${error.msg}`]
  })
  return messages.length ? messages.join('; ') : undefined
}

async function request<T>(method: string, path: string, body?: unknown, isForm = false): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' }
  if (!isForm && body !== undefined) headers['Content-Type'] = 'application/json'
  if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
    const csrf = readCookie('mw_csrf') ?? csrfToken
    if (csrf) headers['X-CSRF-Token'] = csrf
  }
  const response = await fetch(`${BASE}${path}`, {
    method,
    headers,
    credentials: 'include',
    body: body === undefined ? undefined : isForm ? (body as FormData) : JSON.stringify(body),
  })
  const text = await response.text()
  let payload: any = null
  if (text) {
    try {
      payload = JSON.parse(text)
    } catch {
      payload = text
    }
  }
  if (payload && typeof payload === 'object' && typeof payload.csrf_token === 'string' && payload.csrf_token) {
    csrfToken = payload.csrf_token
  }
  if (!response.ok) {
    const error = payload?.error ?? {}
    const details = error.details
    const validationMessage = error.code === 'validation_error'
      ? formatValidationDetails(details)
      : undefined
    throw new ApiError(
      response.status,
      error.code ?? 'request_failed',
      validationMessage ?? error.message ?? `Request failed (${response.status})`,
      details,
    )
  }
  return payload as T
}

export const api = {
  get: <T>(path: string) => request<T>('GET', path),
  post: <T>(path: string, body?: unknown) => request<T>('POST', path, body),
  patch: <T>(path: string, body?: unknown) => request<T>('PATCH', path, body),
  put: <T>(path: string, body?: unknown) => request<T>('PUT', path, body),
  del: <T>(path: string) => request<T>('DELETE', path),
  upload: <T>(path: string, form: FormData) => request<T>('POST', path, form, true),
}

export function queryString(params: Record<string, string | number | boolean | undefined | null>): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== '') search.set(key, String(value))
  }
  const value = search.toString()
  return value ? `?${value}` : ''
}
