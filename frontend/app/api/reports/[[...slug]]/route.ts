import { NextRequest } from 'next/server'
import { createProxy } from '@/lib/proxy'

export async function GET(req: NextRequest, { params }: { params: { slug?: string[] } }) {
  return createProxy(req, '/reports', params.slug)
}
