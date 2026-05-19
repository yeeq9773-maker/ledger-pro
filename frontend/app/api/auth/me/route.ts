import { cookies } from 'next/headers'
import { NextResponse } from 'next/server'

export async function GET() {
  const store = await cookies()
  const role = store.get('user_role')?.value
  const email = store.get('user_email')?.value
  const hasToken = !!store.get('access_token')?.value

  if (!hasToken) {
    return NextResponse.json({ detail: 'Unauthorized' }, { status: 401 })
  }
  return NextResponse.json({ email, role })
}
