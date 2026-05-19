import { NextResponse } from 'next/server'
import { cookies } from 'next/headers'

const FASTAPI = process.env.FASTAPI_URL ?? 'http://localhost:8000'

export async function POST() {
  const store = await cookies()
  const token = store.get('access_token')?.value
  const refreshToken = store.get('refresh_token')?.value

  if (token && refreshToken) {
    await fetch(`${FASTAPI}/api/v1/auth/logout`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
      body: JSON.stringify({ refresh_token: refreshToken }),
    }).catch(() => {})
  }

  const res = NextResponse.json({ ok: true })
  res.cookies.delete('access_token')
  res.cookies.delete('refresh_token')
  res.cookies.delete('user_role')
  res.cookies.delete('user_email')
  return res
}
