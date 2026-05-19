import { NextRequest, NextResponse } from 'next/server'

const FASTAPI = process.env.FASTAPI_URL ?? 'http://localhost:8000'

export async function POST(request: NextRequest) {
  const body = await request.json()
  let response: Response
  try {
    response = await fetch(`${FASTAPI}/api/v1/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
  } catch {
    return NextResponse.json({ detail: 'Backend unavailable' }, { status: 503 })
  }

  if (!response.ok) {
    const data = await response.json().catch(() => ({ detail: 'Login failed' }))
    return NextResponse.json(data, { status: response.status })
  }

  const { access_token, refresh_token } = await response.json()

  // Decode JWT payload to extract role (no signature verification needed here)
  const payload = JSON.parse(Buffer.from(access_token.split('.')[1], 'base64url').toString())

  const res = NextResponse.json({ ok: true })
  const isProduction = process.env.NODE_ENV === 'production'
  const cookieOpts = { httpOnly: true, secure: isProduction, sameSite: 'lax' as const, path: '/' }

  res.cookies.set('access_token', access_token, { ...cookieOpts, maxAge: 60 * 30 })
  res.cookies.set('refresh_token', refresh_token, { ...cookieOpts, maxAge: 60 * 60 * 24 * 7 })
  res.cookies.set('user_role', payload.role ?? '', { ...cookieOpts, maxAge: 60 * 30 })
  res.cookies.set('user_email', body.email ?? '', { ...cookieOpts, maxAge: 60 * 30 })
  return res
}
