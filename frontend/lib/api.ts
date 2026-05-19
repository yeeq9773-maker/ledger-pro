export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message)
    this.name = 'ApiError'
  }
}

// Client-side fetch (browser → /api proxy → FastAPI)
export async function clientFetch(path: string, options: RequestInit = {}): Promise<Response> {
  const response = await fetch(`/api${path}`, {
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  })
  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: 'Request failed' }))
    throw new ApiError(response.status, body.detail ?? 'Request failed')
  }
  return response
}

export async function clientFetchJSON<T>(path: string, options: RequestInit = {}): Promise<T> {
  const res = await clientFetch(path, options)
  return res.json()
}

// Server-side fetch (server component → FastAPI directly)
export async function serverFetchJSON<T>(
  path: string,
  token: string,
  options: RequestInit = {}
): Promise<T> {
  const FASTAPI = process.env.FASTAPI_URL ?? 'http://localhost:8000'
  const response = await fetch(`${FASTAPI}/api/v1${path}`, {
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}`, ...options.headers },
    ...options,
    cache: 'no-store',
  })
  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: 'Request failed' }))
    throw new ApiError(response.status, body.detail ?? 'Request failed')
  }
  return response.json()
}
