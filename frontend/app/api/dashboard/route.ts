import { NextRequest } from 'next/server'
import { createProxy } from '@/lib/proxy'

export async function GET(req: NextRequest) {
  return createProxy(req, '/dashboard')
}
