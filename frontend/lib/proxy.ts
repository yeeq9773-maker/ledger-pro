import { NextRequest, NextResponse } from 'next/server'
import { cookies } from 'next/headers'

const FASTAPI = process.env.FASTAPI_URL ?? 'http://localhost:8000'

export async function createProxy(
  request: NextRequest,
  basePath: string,
  slug: string[] = [],
): Promise<NextResponse> {
  const cookieStore = await cookies()
  const token = cookieStore.get('access_token')?.value

  if (!token) {
    return NextResponse.json({ detail: 'Unauthorized' }, { status: 401 })
  }

  const suffix = slug.length ? `/${slug.map(encodeURIComponent).join('/')}` : ''
  const url = `${FASTAPI}/api/v1${basePath}${suffix}${request.nextUrl.search}`
  const isExport = url.includes('/export')
  const body = ['GET', 'HEAD'].includes(request.method) ? undefined : await request.text()

  let response: Response
  try {
    response = await fetch(url, {
      method: request.method,
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
      body,
    })
  } catch {
    return NextResponse.json({ detail: 'Backend unavailable' }, { status: 503 })
  }

  if (response.status === 401) {
    const res = NextResponse.json({ detail: 'Unauthorized' }, { status: 401 })
    res.cookies.delete('access_token')
    res.cookies.delete('user_role')
    res.cookies.delete('user_email')
    return res
  }

  if (isExport) {
    const buffer = await response.arrayBuffer()
    return new NextResponse(buffer, {
      status: response.status,
      headers: {
        'Content-Type': response.headers.get('Content-Type') ?? 'application/octet-stream',
        'Content-Disposition': response.headers.get('Content-Disposition') ?? 'attachment',
      },
    })
  }

  if (response.status === 204) {
    return new NextResponse(null, { status: 204 })
  }
  const data = await response.json().catch(() => null)
  return NextResponse.json(data ?? {}, { status: response.status })
}
