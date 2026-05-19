import { cookies } from 'next/headers'

export async function getRole(): Promise<string | undefined> {
  const store = await cookies()
  return store.get('user_role')?.value
}

export async function getEmail(): Promise<string | undefined> {
  const store = await cookies()
  return store.get('user_email')?.value
}

export async function getToken(): Promise<string | undefined> {
  const store = await cookies()
  return store.get('access_token')?.value
}

export function canWrite(role: string | undefined): boolean {
  return role === 'admin' || role === 'accountant'
}

export function isAdmin(role: string | undefined): boolean {
  return role === 'admin'
}
