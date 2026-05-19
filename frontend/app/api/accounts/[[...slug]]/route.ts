import { NextRequest } from 'next/server'
import { createProxy } from '@/lib/proxy'

export async function GET(req: NextRequest, { params }: { params: { slug?: string[] } }) {
  return createProxy(req, '/accounts', params.slug)
}
export async function POST(req: NextRequest, { params }: { params: { slug?: string[] } }) {
  return createProxy(req, '/accounts', params.slug)
}
export async function PUT(req: NextRequest, { params }: { params: { slug?: string[] } }) {
  return createProxy(req, '/accounts', params.slug)
}
export async function DELETE(req: NextRequest, { params }: { params: { slug?: string[] } }) {
  return createProxy(req, '/accounts', params.slug)
}
