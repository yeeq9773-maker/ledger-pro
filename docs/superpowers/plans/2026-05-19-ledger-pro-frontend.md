# Ledger Pro Frontend Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Next.js 14 dark-themed frontend for the Ledger Pro accounting API with login, dashboard, accounts/journal-entry CRUD, financial reports with PDF/Excel export, and role-based user management.

**Architecture:** App Router + server components for data loading, client components for mutations. All API calls go through Next.js route handlers that proxy to FastAPI at `http://localhost:8000/api/v1` and keep JWT tokens in httpOnly cookies. A shared `lib/proxy.ts` utility handles token forwarding, 401 cookie-clearing, and binary export streaming.

**Tech Stack:** Next.js 14, React 18, TypeScript 5, Tailwind CSS 3, shadcn/ui, lucide-react, sonner, date-fns

---

## File Map

| File | Responsibility |
|------|---------------|
| `frontend/lib/proxy.ts` | Shared FastAPI proxy — reads cookie, forwards request, handles 401/binary |
| `frontend/lib/api.ts` | Client-side typed fetch to `/api/*` route handlers |
| `frontend/lib/auth.ts` | Server-side cookie reader (role, email) |
| `frontend/middleware.ts` | Redirect unauthenticated users to `/login` |
| `frontend/app/layout.tsx` | Root layout — html `dark` class, Sonner toaster |
| `frontend/app/(auth)/login/page.tsx` | Login form |
| `frontend/app/api/auth/login/route.ts` | Auth proxy — sets httpOnly cookie on success |
| `frontend/app/api/auth/logout/route.ts` | Clears auth cookies |
| `frontend/app/api/accounts/[[...slug]]/route.ts` | Accounts proxy |
| `frontend/app/api/journal-entries/[[...slug]]/route.ts` | Journal entries proxy |
| `frontend/app/api/reports/[[...slug]]/route.ts` | Reports proxy + binary export |
| `frontend/app/api/users/[[...slug]]/route.ts` | Users proxy |
| `frontend/app/api/dashboard/route.ts` | Dashboard proxy |
| `frontend/app/(app)/layout.tsx` | Protected shell — Sidebar + Topbar |
| `frontend/app/(app)/page.tsx` | Dashboard page |
| `frontend/app/(app)/accounts/page.tsx` | Accounts CRUD |
| `frontend/app/(app)/journal-entries/page.tsx` | Journal entries CRUD |
| `frontend/app/(app)/reports/income-statement/page.tsx` | Income statement report |
| `frontend/app/(app)/reports/balance-sheet/page.tsx` | Balance sheet report |
| `frontend/app/(app)/reports/trial-balance/page.tsx` | Trial balance report |
| `frontend/app/(app)/reports/cash-flow/page.tsx` | Cash flow report |
| `frontend/app/(app)/users/page.tsx` | User management (admin only) |
| `frontend/components/layout/Sidebar.tsx` | Dark sidebar with nav links |
| `frontend/components/layout/Topbar.tsx` | Top bar with user info + logout |
| `frontend/components/shared/ConfirmDialog.tsx` | Delete confirmation dialog |
| `frontend/components/shared/ExportButtons.tsx` | PDF + Excel download buttons |

---

## Task 1: Project Scaffold + Core Infrastructure

**Files:**
- Create: `frontend/` (Next.js app)
- Create: `frontend/lib/proxy.ts`
- Create: `frontend/lib/api.ts`
- Create: `frontend/lib/auth.ts`
- Create: `frontend/middleware.ts`
- Create: `frontend/app/layout.tsx`
- Create: `frontend/.env.local`

- [ ] **Step 1: Scaffold Next.js app**

Run from `ledger-pro/`:
```bash
npx create-next-app@14 frontend --typescript --tailwind --eslint --app --no-src-dir --import-alias "@/*" --no-git
```
Answer the prompts: yes TypeScript, yes ESLint, yes Tailwind, yes App Router, no src dir, `@/*` alias.

- [ ] **Step 2: Install dependencies**

```bash
cd frontend
npm install sonner date-fns lucide-react
npm install -D @types/node
```

- [ ] **Step 3: Init shadcn/ui**

```bash
npx shadcn@latest init
```
When prompted: **Dark** theme, **Slate** base color, default component path (`@/components/ui`).

Then add required components:
```bash
npx shadcn@latest add button card table badge input label form dialog dropdown-menu separator select textarea
```

- [ ] **Step 4: Create `.env.local`**

Create `frontend/.env.local`:
```
FASTAPI_URL=http://localhost:8000
```

- [ ] **Step 5: Create `lib/proxy.ts`**

Create `frontend/lib/proxy.ts`:
```typescript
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

  const suffix = slug.length ? `/${slug.join('/')}` : ''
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

  const data = await response.json().catch(() => null)
  return NextResponse.json(data ?? {}, { status: response.status })
}
```

- [ ] **Step 6: Create `lib/api.ts`**

Create `frontend/lib/api.ts`:
```typescript
export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message)
  }
}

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
```

- [ ] **Step 7: Create `lib/auth.ts`**

Create `frontend/lib/auth.ts`:
```typescript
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
```

- [ ] **Step 8: Create `middleware.ts`**

Create `frontend/middleware.ts`:
```typescript
import { NextResponse } from 'next/server'
import type { NextRequest } from 'next/server'

export function middleware(request: NextRequest) {
  const token = request.cookies.get('access_token')
  const isLoginPage = request.nextUrl.pathname === '/login'

  if (!token && !isLoginPage) {
    return NextResponse.redirect(new URL('/login', request.url))
  }
  if (token && isLoginPage) {
    return NextResponse.redirect(new URL('/', request.url))
  }
  return NextResponse.next()
}

export const config = {
  matcher: ['/((?!api|_next/static|_next/image|favicon.ico).*)'],
}
```

- [ ] **Step 9: Update root layout for dark mode and Sonner**

Replace `frontend/app/layout.tsx`:
```typescript
import type { Metadata } from 'next'
import { Inter } from 'next/font/google'
import { Toaster } from 'sonner'
import './globals.css'

const inter = Inter({ subsets: ['latin'] })

export const metadata: Metadata = { title: 'Ledger Pro', description: 'Double-entry bookkeeping' }

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="dark">
      <body className={inter.className}>
        {children}
        <Toaster position="bottom-right" richColors />
      </body>
    </html>
  )
}
```

- [ ] **Step 10: Verify setup**

```bash
cd frontend && npm run dev
```
Expected: server starts at `http://localhost:3000`, navigating there redirects to `/login` (middleware kicks in, blank page is fine for now).

- [ ] **Step 11: Commit**

```bash
cd .. && git add frontend/ && git commit -m "feat: Next.js frontend scaffold with proxy, auth utils, middleware"
```

---

## Task 2: Auth Route Handlers + Login Page

**Files:**
- Create: `frontend/app/api/auth/login/route.ts`
- Create: `frontend/app/api/auth/logout/route.ts`
- Create: `frontend/app/(auth)/login/page.tsx`

- [ ] **Step 1: Create login route handler**

Create `frontend/app/api/auth/login/route.ts`:
```typescript
import { NextRequest, NextResponse } from 'next/server'

const FASTAPI = process.env.FASTAPI_URL ?? 'http://localhost:8000'

export async function POST(request: NextRequest) {
  const body = await request.text()

  let response: Response
  try {
    response = await fetch(`${FASTAPI}/api/v1/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body,
    })
  } catch {
    return NextResponse.json({ detail: 'Backend unavailable' }, { status: 503 })
  }

  if (!response.ok) {
    const data = await response.json().catch(() => ({ detail: 'Login failed' }))
    return NextResponse.json(data, { status: response.status })
  }

  const data = await response.json()
  const res = NextResponse.json({ ok: true }, { status: 200 })

  res.cookies.set('access_token', data.access_token, {
    httpOnly: true,
    secure: process.env.NODE_ENV === 'production',
    sameSite: 'lax',
    path: '/',
    maxAge: 60 * 30, // 30 minutes
  })

  // Non-httpOnly so client can read role for UI gating
  res.cookies.set('user_role', data.role ?? '', {
    httpOnly: false,
    sameSite: 'lax',
    path: '/',
    maxAge: 60 * 30,
  })
  res.cookies.set('user_email', data.email ?? '', {
    httpOnly: false,
    sameSite: 'lax',
    path: '/',
    maxAge: 60 * 30,
  })

  return res
}
```

Note: FastAPI login returns `{ access_token, refresh_token }` but not `role`/`email` directly. After login, we need to call `/api/v1/users/me` to get the user's role and email. Update the route handler:

```typescript
import { NextRequest, NextResponse } from 'next/server'

const FASTAPI = process.env.FASTAPI_URL ?? 'http://localhost:8000'

export async function POST(request: NextRequest) {
  const body = await request.text()

  let response: Response
  try {
    response = await fetch(`${FASTAPI}/api/v1/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body,
    })
  } catch {
    return NextResponse.json({ detail: 'Backend unavailable' }, { status: 503 })
  }

  if (!response.ok) {
    const data = await response.json().catch(() => ({ detail: 'Login failed' }))
    return NextResponse.json(data, { status: response.status })
  }

  const { access_token } = await response.json()

  // Fetch user profile to get role + email
  const meRes = await fetch(`${FASTAPI}/api/v1/users/me`, {
    headers: { Authorization: `Bearer ${access_token}` },
  })
  const me = meRes.ok ? await meRes.json() : {}

  const res = NextResponse.json({ ok: true }, { status: 200 })
  res.cookies.set('access_token', access_token, {
    httpOnly: true,
    secure: process.env.NODE_ENV === 'production',
    sameSite: 'lax',
    path: '/',
    maxAge: 60 * 30,
  })
  res.cookies.set('user_role', me.role ?? 'viewer', {
    httpOnly: false,
    sameSite: 'lax',
    path: '/',
    maxAge: 60 * 30,
  })
  res.cookies.set('user_email', me.email ?? '', {
    httpOnly: false,
    sameSite: 'lax',
    path: '/',
    maxAge: 60 * 30,
  })
  return res
}
```

- [ ] **Step 2: Create logout route handler**

Create `frontend/app/api/auth/logout/route.ts`:
```typescript
import { NextResponse } from 'next/server'

export async function POST() {
  const res = NextResponse.json({ ok: true })
  res.cookies.delete('access_token')
  res.cookies.delete('user_role')
  res.cookies.delete('user_email')
  return res
}
```

- [ ] **Step 3: Create login page**

Create `frontend/app/(auth)/login/page.tsx`:
```typescript
'use client'
import { useState } from 'react'
import { useRouter } from 'next/navigation'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'

export default function LoginPage() {
  const router = useRouter()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      const res = await fetch('/api/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
      })
      if (!res.ok) {
        const body = await res.json()
        setError(body.detail ?? 'Invalid email or password')
        return
      }
      router.push('/')
      router.refresh()
    } catch {
      toast.error('Could not reach server, try again')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-background">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <CardTitle className="text-2xl text-center">Ledger Pro</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="email">Email</Label>
              <Input
                id="email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                autoFocus
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="password">Password</Label>
              <Input
                id="password"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>
            {error && <p className="text-sm text-destructive">{error}</p>}
            <Button type="submit" className="w-full" disabled={loading}>
              {loading ? 'Signing in…' : 'Sign in'}
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  )
}
```

- [ ] **Step 4: Check FastAPI `/users/me` endpoint exists**

The backend needs a `GET /api/v1/users/me` endpoint. Check `backend/app/api/v1/users.py`:
```bash
grep -n "me" backend/app/api/v1/users.py
```
If it doesn't exist, add it to `backend/app/api/v1/users.py` before the `/{user_id}` route:
```python
@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user
```

- [ ] **Step 5: Verify login works**

Start the FastAPI backend (if not already running):
```bash
cd backend && .venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
```
Start the frontend:
```bash
cd frontend && npm run dev
```
Open `http://localhost:3000` — should redirect to `/login`. Enter valid credentials (create a user via Swagger at `http://localhost:8000/docs` first if needed). Verify redirect to `/` after login.

- [ ] **Step 6: Commit**

```bash
git add frontend/app/api/auth/ frontend/app/\(auth\)/ backend/app/api/v1/users.py
git commit -m "feat: auth route handlers and login page"
```

---

## Task 3: App Shell — Layout, Sidebar, Topbar

**Files:**
- Create: `frontend/components/layout/Sidebar.tsx`
- Create: `frontend/components/layout/Topbar.tsx`
- Create: `frontend/app/(app)/layout.tsx`
- Create: `frontend/components/shared/ConfirmDialog.tsx`
- Create: `frontend/components/shared/ExportButtons.tsx`

- [ ] **Step 1: Create Sidebar**

Create `frontend/components/layout/Sidebar.tsx`:
```typescript
'use client'
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { cn } from '@/lib/utils'
import {
  LayoutDashboard, BookOpen, FileText, TrendingUp,
  Scale, BarChart3, Waves, Users, ChevronDown, ChevronRight,
} from 'lucide-react'
import { useState } from 'react'

const NAV = [
  { href: '/', label: 'Dashboard', icon: LayoutDashboard },
  { href: '/accounts', label: 'Accounts', icon: BookOpen },
  { href: '/journal-entries', label: 'Journal Entries', icon: FileText },
]

const REPORTS = [
  { href: '/reports/income-statement', label: 'Income Statement', icon: TrendingUp },
  { href: '/reports/balance-sheet', label: 'Balance Sheet', icon: Scale },
  { href: '/reports/trial-balance', label: 'Trial Balance', icon: BarChart3 },
  { href: '/reports/cash-flow', label: 'Cash Flow', icon: Waves },
]

interface SidebarProps {
  role: string
}

export function Sidebar({ role }: SidebarProps) {
  const pathname = usePathname()
  const [reportsOpen, setReportsOpen] = useState(pathname.startsWith('/reports'))

  return (
    <aside className="w-60 shrink-0 flex flex-col h-screen bg-zinc-900 border-r border-zinc-800">
      <div className="px-6 py-5 border-b border-zinc-800">
        <span className="font-bold text-lg text-white">Ledger Pro</span>
      </div>
      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        {NAV.map(({ href, label, icon: Icon }) => (
          <Link
            key={href}
            href={href}
            className={cn(
              'flex items-center gap-3 px-3 py-2 rounded-md text-sm font-medium transition-colors',
              pathname === href
                ? 'bg-zinc-700 text-white'
                : 'text-zinc-400 hover:bg-zinc-800 hover:text-white',
            )}
          >
            <Icon size={16} />
            {label}
          </Link>
        ))}

        {/* Reports collapsible */}
        <button
          onClick={() => setReportsOpen((o) => !o)}
          className="w-full flex items-center gap-3 px-3 py-2 rounded-md text-sm font-medium text-zinc-400 hover:bg-zinc-800 hover:text-white transition-colors"
        >
          <BarChart3 size={16} />
          <span className="flex-1 text-left">Reports</span>
          {reportsOpen ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
        </button>
        {reportsOpen && (
          <div className="ml-4 space-y-1">
            {REPORTS.map(({ href, label, icon: Icon }) => (
              <Link
                key={href}
                href={href}
                className={cn(
                  'flex items-center gap-3 px-3 py-2 rounded-md text-sm transition-colors',
                  pathname === href
                    ? 'bg-zinc-700 text-white'
                    : 'text-zinc-400 hover:bg-zinc-800 hover:text-white',
                )}
              >
                <Icon size={14} />
                {label}
              </Link>
            ))}
          </div>
        )}

        {role === 'admin' && (
          <Link
            href="/users"
            className={cn(
              'flex items-center gap-3 px-3 py-2 rounded-md text-sm font-medium transition-colors',
              pathname === '/users'
                ? 'bg-zinc-700 text-white'
                : 'text-zinc-400 hover:bg-zinc-800 hover:text-white',
            )}
          >
            <Users size={16} />
            Users
          </Link>
        )}
      </nav>
    </aside>
  )
}
```

- [ ] **Step 2: Create Topbar**

Create `frontend/components/layout/Topbar.tsx`:
```typescript
'use client'
import { useRouter } from 'next/navigation'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { LogOut, User } from 'lucide-react'

interface TopbarProps {
  email: string
  role: string
}

export function Topbar({ email, role }: TopbarProps) {
  const router = useRouter()

  async function handleLogout() {
    await fetch('/api/auth/logout', { method: 'POST' })
    router.push('/login')
    router.refresh()
    toast.success('Logged out')
  }

  return (
    <header className="h-14 flex items-center justify-end px-6 border-b border-zinc-800 bg-zinc-900/50 backdrop-blur">
      <div className="flex items-center gap-3">
        <div className="flex items-center gap-2 text-sm text-zinc-400">
          <User size={14} />
          <span>{email}</span>
          <span className="text-xs bg-zinc-800 text-zinc-300 px-2 py-0.5 rounded-full capitalize">
            {role}
          </span>
        </div>
        <Button variant="ghost" size="sm" onClick={handleLogout} className="text-zinc-400 hover:text-white">
          <LogOut size={14} className="mr-1" />
          Logout
        </Button>
      </div>
    </header>
  )
}
```

- [ ] **Step 3: Create protected layout**

Create `frontend/app/(app)/layout.tsx`:
```typescript
import { redirect } from 'next/navigation'
import { getRole, getEmail } from '@/lib/auth'
import { Sidebar } from '@/components/layout/Sidebar'
import { Topbar } from '@/components/layout/Topbar'

export default async function AppLayout({ children }: { children: React.ReactNode }) {
  const role = await getRole()
  const email = await getEmail()

  if (!role) redirect('/login')

  return (
    <div className="flex h-screen bg-background text-foreground overflow-hidden">
      <Sidebar role={role} />
      <div className="flex-1 flex flex-col min-w-0">
        <Topbar email={email ?? ''} role={role} />
        <main className="flex-1 overflow-y-auto p-6">{children}</main>
      </div>
    </div>
  )
}
```

- [ ] **Step 4: Create ConfirmDialog**

Create `frontend/components/shared/ConfirmDialog.tsx`:
```typescript
'use client'
import {
  Dialog, DialogContent, DialogDescription,
  DialogFooter, DialogHeader, DialogTitle, DialogTrigger,
} from '@/components/ui/dialog'
import { Button } from '@/components/ui/button'
import { useState } from 'react'

interface ConfirmDialogProps {
  title: string
  description: string
  onConfirm: () => Promise<void>
  trigger: React.ReactNode
}

export function ConfirmDialog({ title, description, onConfirm, trigger }: ConfirmDialogProps) {
  const [open, setOpen] = useState(false)
  const [loading, setLoading] = useState(false)

  async function handleConfirm() {
    setLoading(true)
    try {
      await onConfirm()
      setOpen(false)
    } finally {
      setLoading(false)
    }
  }

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>{trigger}</DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          <DialogDescription>{description}</DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <Button variant="outline" onClick={() => setOpen(false)} disabled={loading}>
            Cancel
          </Button>
          <Button variant="destructive" onClick={handleConfirm} disabled={loading}>
            {loading ? 'Deleting…' : 'Delete'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
```

- [ ] **Step 5: Create ExportButtons**

Create `frontend/components/shared/ExportButtons.tsx`:
```typescript
'use client'
import { Button } from '@/components/ui/button'
import { FileDown } from 'lucide-react'
import { toast } from 'sonner'

interface ExportButtonsProps {
  reportType: 'income-statement' | 'balance-sheet' | 'trial-balance' | 'cash-flow'
  params: Record<string, string>
  canExport: boolean
}

export function ExportButtons({ reportType, params, canExport }: ExportButtonsProps) {
  if (!canExport) return null

  async function download(format: 'pdf' | 'excel') {
    const qs = new URLSearchParams({ ...params, format }).toString()
    try {
      const res = await fetch(`/api/reports/${reportType}/export?${qs}`)
      if (!res.ok) { toast.error('Export failed'); return }
      const blob = await res.blob()
      const ext = format === 'pdf' ? 'pdf' : 'xlsx'
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `${reportType}.${ext}`
      a.click()
      URL.revokeObjectURL(url)
    } catch {
      toast.error('Could not reach server, try again')
    }
  }

  return (
    <div className="flex gap-2">
      <Button variant="outline" size="sm" onClick={() => download('pdf')}>
        <FileDown size={14} className="mr-1" /> PDF
      </Button>
      <Button variant="outline" size="sm" onClick={() => download('excel')}>
        <FileDown size={14} className="mr-1" /> Excel
      </Button>
    </div>
  )
}
```

- [ ] **Step 6: Verify shell renders**

Navigate to `http://localhost:3000` after logging in — you should see the dark sidebar + topbar. The main area will be blank (dashboard not built yet).

- [ ] **Step 7: Commit**

```bash
git add frontend/components/ frontend/app/\(app\)/layout.tsx
git commit -m "feat: app shell with sidebar, topbar, confirm dialog, export buttons"
```

---

## Task 4: Dashboard Route Handler + Page

**Files:**
- Create: `frontend/app/api/dashboard/route.ts`
- Create: `frontend/app/(app)/page.tsx`

- [ ] **Step 1: Create dashboard route handler**

Create `frontend/app/api/dashboard/route.ts`:
```typescript
import { NextRequest } from 'next/server'
import { createProxy } from '@/lib/proxy'

export async function GET(request: NextRequest) {
  return createProxy(request, '/dashboard')
}
```

- [ ] **Step 2: Create dashboard page**

Create `frontend/app/(app)/page.tsx`:
```typescript
import { cookies } from 'next/headers'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { formatDate } from 'date-fns'

async function getDashboard() {
  const cookieStore = await cookies()
  const token = cookieStore.get('access_token')?.value
  const res = await fetch(`${process.env.FASTAPI_URL}/api/v1/dashboard`, {
    headers: { Authorization: `Bearer ${token}` },
    cache: 'no-store',
  })
  if (!res.ok) return null
  return res.json()
}

function fmt(value: string | number) {
  return Number(value).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

export default async function DashboardPage() {
  const data = await getDashboard()

  if (!data) {
    return <p className="text-zinc-400">Could not load dashboard data.</p>
  }

  const kpis = [
    { label: 'Total Assets', value: data.total_assets, color: 'text-blue-400' },
    { label: 'Total Liabilities', value: data.total_liabilities, color: 'text-red-400' },
    { label: 'Equity', value: data.equity, color: 'text-purple-400' },
    { label: 'Net Income (Month)', value: data.net_income_current_month, color: 'text-green-400' },
  ]

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Dashboard</h1>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {kpis.map(({ label, value, color }) => (
          <Card key={label} className="bg-zinc-900 border-zinc-800">
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-medium text-zinc-400">{label}</CardTitle>
            </CardHeader>
            <CardContent>
              <p className={`text-2xl font-bold ${color}`}>${fmt(value)}</p>
            </CardContent>
          </Card>
        ))}
      </div>

      <Card className="bg-zinc-900 border-zinc-800">
        <CardHeader>
          <CardTitle className="text-base">Recent Journal Entries</CardTitle>
        </CardHeader>
        <CardContent>
          {data.recent_entries.length === 0 ? (
            <p className="text-sm text-zinc-500">No journal entries yet.</p>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-zinc-800 text-zinc-400 text-left">
                  <th className="pb-2 font-medium">Date</th>
                  <th className="pb-2 font-medium">Description</th>
                  <th className="pb-2 font-medium">Reference</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-800">
                {data.recent_entries.map((e: { id: string; date: string; description: string; reference: string | null }) => (
                  <tr key={e.id} className="py-2">
                    <td className="py-2 text-zinc-300">{e.date}</td>
                    <td className="py-2 text-zinc-300">{e.description}</td>
                    <td className="py-2 text-zinc-500">{e.reference ?? '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
```

- [ ] **Step 3: Verify dashboard**

Open `http://localhost:3000` — should show 4 KPI cards and recent entries table.

- [ ] **Step 4: Commit**

```bash
git add frontend/app/api/dashboard/ frontend/app/\(app\)/page.tsx
git commit -m "feat: dashboard with KPI cards and recent entries"
```

---

## Task 5: Accounts CRUD

**Files:**
- Create: `frontend/app/api/accounts/[[...slug]]/route.ts`
- Create: `frontend/app/(app)/accounts/page.tsx`

- [ ] **Step 1: Create accounts route handler**

Create `frontend/app/api/accounts/[[...slug]]/route.ts`:
```typescript
import { NextRequest } from 'next/server'
import { createProxy } from '@/lib/proxy'

type Params = { params: Promise<{ slug?: string[] }> }

export async function GET(req: NextRequest, { params }: Params) {
  return createProxy(req, '/accounts', (await params).slug)
}
export async function POST(req: NextRequest, { params }: Params) {
  return createProxy(req, '/accounts', (await params).slug)
}
export async function PATCH(req: NextRequest, { params }: Params) {
  return createProxy(req, '/accounts', (await params).slug)
}
export async function DELETE(req: NextRequest, { params }: Params) {
  return createProxy(req, '/accounts', (await params).slug)
}
```

- [ ] **Step 2: Create accounts page**

Create `frontend/app/(app)/accounts/page.tsx`:
```typescript
import { cookies } from 'next/headers'
import { getRole } from '@/lib/auth'
import { canWrite, isAdmin } from '@/lib/auth'
import { Badge } from '@/components/ui/badge'
import { AccountsClient } from './AccountsClient'

const TYPE_COLORS: Record<string, string> = {
  ASSET: 'bg-blue-900 text-blue-200',
  LIABILITY: 'bg-red-900 text-red-200',
  EQUITY: 'bg-purple-900 text-purple-200',
  REVENUE: 'bg-green-900 text-green-200',
  EXPENSE: 'bg-orange-900 text-orange-200',
}

async function getAccounts() {
  const cookieStore = await cookies()
  const token = cookieStore.get('access_token')?.value
  const res = await fetch(`${process.env.FASTAPI_URL}/api/v1/accounts`, {
    headers: { Authorization: `Bearer ${token}` },
    cache: 'no-store',
  })
  if (!res.ok) return []
  return res.json()
}

export default async function AccountsPage() {
  const [accounts, role] = await Promise.all([getAccounts(), getRole()])
  return (
    <AccountsClient
      accounts={accounts}
      canWrite={canWrite(role)}
      canDelete={isAdmin(role)}
      typeColors={TYPE_COLORS}
    />
  )
}
```

Create `frontend/app/(app)/accounts/AccountsClient.tsx`:
```typescript
'use client'
import { useState } from 'react'
import { useRouter } from 'next/navigation'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from '@/components/ui/dialog'
import { ConfirmDialog } from '@/components/shared/ConfirmDialog'
import { clientFetchJSON } from '@/lib/api'
import { Pencil, Trash2, Plus } from 'lucide-react'

interface Account {
  id: string; code: string; name: string; type: string
  cash_flow_category: string | null; is_active: boolean
}

interface Props {
  accounts: Account[]
  canWrite: boolean
  canDelete: boolean
  typeColors: Record<string, string>
}

const ACCOUNT_TYPES = ['ASSET', 'LIABILITY', 'EQUITY', 'REVENUE', 'EXPENSE']
const CF_CATS = ['OPERATING', 'INVESTING', 'FINANCING']

function AccountForm({
  initial, onSubmit, loading,
}: {
  initial?: Partial<Account>
  onSubmit: (data: Omit<Account, 'id' | 'is_active'>) => void
  loading: boolean
}) {
  const [code, setCode] = useState(initial?.code ?? '')
  const [name, setName] = useState(initial?.name ?? '')
  const [type, setType] = useState(initial?.type ?? 'ASSET')
  const [cfCat, setCfCat] = useState(initial?.cash_flow_category ?? '')

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-4">
        <div className="space-y-2">
          <Label>Code</Label>
          <Input value={code} onChange={(e) => setCode(e.target.value)} placeholder="1000" />
        </div>
        <div className="space-y-2">
          <Label>Name</Label>
          <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="Cash" />
        </div>
      </div>
      <div className="space-y-2">
        <Label>Type</Label>
        <Select value={type} onValueChange={setType}>
          <SelectTrigger><SelectValue /></SelectTrigger>
          <SelectContent>
            {ACCOUNT_TYPES.map((t) => <SelectItem key={t} value={t}>{t}</SelectItem>)}
          </SelectContent>
        </Select>
      </div>
      <div className="space-y-2">
        <Label>Cash Flow Category (optional)</Label>
        <Select value={cfCat} onValueChange={setCfCat}>
          <SelectTrigger><SelectValue placeholder="None" /></SelectTrigger>
          <SelectContent>
            <SelectItem value="">None</SelectItem>
            {CF_CATS.map((c) => <SelectItem key={c} value={c}>{c}</SelectItem>)}
          </SelectContent>
        </Select>
      </div>
      <Button
        className="w-full"
        disabled={loading || !code || !name}
        onClick={() => onSubmit({ code, name, type, cash_flow_category: cfCat || null })}
      >
        {loading ? 'Saving…' : 'Save'}
      </Button>
    </div>
  )
}

export function AccountsClient({ accounts, canWrite, canDelete, typeColors }: Props) {
  const router = useRouter()
  const [createOpen, setCreateOpen] = useState(false)
  const [editAccount, setEditAccount] = useState<Account | null>(null)
  const [loading, setLoading] = useState(false)

  async function handleCreate(data: Omit<Account, 'id' | 'is_active'>) {
    setLoading(true)
    try {
      await clientFetchJSON('/accounts', { method: 'POST', body: JSON.stringify(data) })
      toast.success('Account created')
      setCreateOpen(false)
      router.refresh()
    } catch (e: unknown) {
      toast.error(e instanceof Error ? e.message : 'Failed to create account')
    } finally {
      setLoading(false)
    }
  }

  async function handleEdit(data: Omit<Account, 'id' | 'is_active'>) {
    if (!editAccount) return
    setLoading(true)
    try {
      await clientFetchJSON(`/accounts/${editAccount.id}`, { method: 'PATCH', body: JSON.stringify(data) })
      toast.success('Account updated')
      setEditAccount(null)
      router.refresh()
    } catch (e: unknown) {
      toast.error(e instanceof Error ? e.message : 'Failed to update account')
    } finally {
      setLoading(false)
    }
  }

  async function handleDelete(id: string) {
    await clientFetchJSON(`/accounts/${id}`, { method: 'DELETE' })
    toast.success('Account deleted')
    router.refresh()
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Accounts</h1>
        {canWrite && (
          <Dialog open={createOpen} onOpenChange={setCreateOpen}>
            <DialogTrigger asChild>
              <Button size="sm"><Plus size={14} className="mr-1" />New Account</Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader><DialogTitle>Create Account</DialogTitle></DialogHeader>
              <AccountForm onSubmit={handleCreate} loading={loading} />
            </DialogContent>
          </Dialog>
        )}
      </div>

      <div className="rounded-lg border border-zinc-800 overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-zinc-900">
            <tr className="border-b border-zinc-800 text-zinc-400 text-left">
              <th className="px-4 py-3 font-medium">Code</th>
              <th className="px-4 py-3 font-medium">Name</th>
              <th className="px-4 py-3 font-medium">Type</th>
              <th className="px-4 py-3 font-medium">CF Category</th>
              <th className="px-4 py-3 font-medium">Status</th>
              {(canWrite || canDelete) && <th className="px-4 py-3" />}
            </tr>
          </thead>
          <tbody className="divide-y divide-zinc-800 bg-zinc-950">
            {accounts.map((a) => (
              <tr key={a.id} className="hover:bg-zinc-900/50">
                <td className="px-4 py-3 text-zinc-300 font-mono">{a.code}</td>
                <td className="px-4 py-3 text-zinc-200">{a.name}</td>
                <td className="px-4 py-3">
                  <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${typeColors[a.type]}`}>
                    {a.type}
                  </span>
                </td>
                <td className="px-4 py-3 text-zinc-400">{a.cash_flow_category ?? '—'}</td>
                <td className="px-4 py-3">
                  <Badge variant={a.is_active ? 'default' : 'secondary'}>
                    {a.is_active ? 'Active' : 'Inactive'}
                  </Badge>
                </td>
                {(canWrite || canDelete) && (
                  <td className="px-4 py-3">
                    <div className="flex gap-2 justify-end">
                      {canWrite && (
                        <Button variant="ghost" size="icon" className="h-7 w-7" onClick={() => setEditAccount(a)}>
                          <Pencil size={13} />
                        </Button>
                      )}
                      {canDelete && (
                        <ConfirmDialog
                          title="Delete account"
                          description={`Delete "${a.name}"? This cannot be undone.`}
                          onConfirm={() => handleDelete(a.id)}
                          trigger={
                            <Button variant="ghost" size="icon" className="h-7 w-7 text-red-400 hover:text-red-300">
                              <Trash2 size={13} />
                            </Button>
                          }
                        />
                      )}
                    </div>
                  </td>
                )}
              </tr>
            ))}
            {accounts.length === 0 && (
              <tr><td colSpan={6} className="px-4 py-8 text-center text-zinc-500">No accounts yet.</td></tr>
            )}
          </tbody>
        </table>
      </div>

      {/* Edit dialog */}
      <Dialog open={!!editAccount} onOpenChange={(o) => !o && setEditAccount(null)}>
        <DialogContent>
          <DialogHeader><DialogTitle>Edit Account</DialogTitle></DialogHeader>
          {editAccount && <AccountForm initial={editAccount} onSubmit={handleEdit} loading={loading} />}
        </DialogContent>
      </Dialog>
    </div>
  )
}
```

- [ ] **Step 3: Verify accounts page**

Navigate to `http://localhost:3000/accounts` — should show the accounts table and a "New Account" button (if admin/accountant).

- [ ] **Step 4: Commit**

```bash
git add frontend/app/api/accounts/ frontend/app/\(app\)/accounts/
git commit -m "feat: accounts CRUD page with role-based create/edit/delete"
```

---

## Task 6: Journal Entries CRUD

**Files:**
- Create: `frontend/app/api/journal-entries/[[...slug]]/route.ts`
- Create: `frontend/app/(app)/journal-entries/page.tsx`
- Create: `frontend/app/(app)/journal-entries/JournalEntriesClient.tsx`

- [ ] **Step 1: Create journal-entries route handler**

Create `frontend/app/api/journal-entries/[[...slug]]/route.ts`:
```typescript
import { NextRequest } from 'next/server'
import { createProxy } from '@/lib/proxy'

type Params = { params: Promise<{ slug?: string[] }> }

export async function GET(req: NextRequest, { params }: Params) {
  return createProxy(req, '/journal-entries', (await params).slug)
}
export async function POST(req: NextRequest, { params }: Params) {
  return createProxy(req, '/journal-entries', (await params).slug)
}
export async function DELETE(req: NextRequest, { params }: Params) {
  return createProxy(req, '/journal-entries', (await params).slug)
}
```

- [ ] **Step 2: Create journal entries server page**

Create `frontend/app/(app)/journal-entries/page.tsx`:
```typescript
import { cookies } from 'next/headers'
import { canWrite, isAdmin, getRole } from '@/lib/auth'
import { JournalEntriesClient } from './JournalEntriesClient'

async function getEntries() {
  const cookieStore = await cookies()
  const token = cookieStore.get('access_token')?.value
  const res = await fetch(`${process.env.FASTAPI_URL}/api/v1/journal-entries?limit=50`, {
    headers: { Authorization: `Bearer ${token}` },
    cache: 'no-store',
  })
  if (!res.ok) return []
  return res.json()
}

async function getAccounts() {
  const cookieStore = await cookies()
  const token = cookieStore.get('access_token')?.value
  const res = await fetch(`${process.env.FASTAPI_URL}/api/v1/accounts`, {
    headers: { Authorization: `Bearer ${token}` },
    cache: 'no-store',
  })
  if (!res.ok) return []
  return res.json()
}

export default async function JournalEntriesPage() {
  const [entries, accounts, role] = await Promise.all([getEntries(), getAccounts(), getRole()])
  return (
    <JournalEntriesClient
      entries={entries}
      accounts={accounts}
      canWrite={canWrite(role)}
      canDelete={isAdmin(role)}
    />
  )
}
```

- [ ] **Step 3: Create journal entries client component**

Create `frontend/app/(app)/journal-entries/JournalEntriesClient.tsx`:
```typescript
'use client'
import { useState } from 'react'
import { useRouter } from 'next/navigation'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from '@/components/ui/dialog'
import { ConfirmDialog } from '@/components/shared/ConfirmDialog'
import { clientFetchJSON } from '@/lib/api'
import { Plus, Trash2, ChevronDown, ChevronRight } from 'lucide-react'

interface Line { account_id: string; debit: string; credit: string }
interface EntryLine { id: string; account_id: string; debit: string; credit: string; account: { code: string; name: string } }
interface Entry { id: string; date: string; description: string; reference: string | null; lines: EntryLine[] }
interface Account { id: string; code: string; name: string }

interface Props { entries: Entry[]; accounts: Account[]; canWrite: boolean; canDelete: boolean }

function NewEntryForm({ accounts, onClose }: { accounts: Account[]; onClose: () => void }) {
  const router = useRouter()
  const [date, setDate] = useState(new Date().toISOString().slice(0, 10))
  const [description, setDescription] = useState('')
  const [reference, setReference] = useState('')
  const [lines, setLines] = useState<Line[]>([
    { account_id: '', debit: '', credit: '' },
    { account_id: '', debit: '', credit: '' },
  ])
  const [loading, setLoading] = useState(false)

  const totalDebit = lines.reduce((s, l) => s + (parseFloat(l.debit) || 0), 0)
  const totalCredit = lines.reduce((s, l) => s + (parseFloat(l.credit) || 0), 0)
  const balanced = Math.abs(totalDebit - totalCredit) < 0.001 && totalDebit > 0
  const valid = balanced && lines.length >= 2 && description && lines.every((l) => l.account_id)

  function updateLine(i: number, field: keyof Line, value: string) {
    setLines((prev) => prev.map((l, idx) => idx === i ? { ...l, [field]: value } : l))
  }
  function addLine() { setLines((prev) => [...prev, { account_id: '', debit: '', credit: '' }]) }
  function removeLine(i: number) { setLines((prev) => prev.filter((_, idx) => idx !== i)) }

  async function handleSubmit() {
    setLoading(true)
    try {
      await clientFetchJSON('/journal-entries', {
        method: 'POST',
        body: JSON.stringify({
          date, description, reference: reference || null,
          lines: lines.map((l) => ({
            account_id: l.account_id,
            debit: parseFloat(l.debit) || 0,
            credit: parseFloat(l.credit) || 0,
          })),
        }),
      })
      toast.success('Journal entry created')
      onClose()
      router.refresh()
    } catch (e: unknown) {
      toast.error(e instanceof Error ? e.message : 'Failed to create entry')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-4 max-h-[70vh] overflow-y-auto pr-1">
      <div className="grid grid-cols-2 gap-4">
        <div className="space-y-2">
          <Label>Date</Label>
          <Input type="date" value={date} onChange={(e) => setDate(e.target.value)} />
        </div>
        <div className="space-y-2">
          <Label>Reference</Label>
          <Input value={reference} onChange={(e) => setReference(e.target.value)} placeholder="Optional" />
        </div>
      </div>
      <div className="space-y-2">
        <Label>Description</Label>
        <Input value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Transaction description" />
      </div>

      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <Label>Lines</Label>
          <div className={`text-xs px-2 py-1 rounded ${balanced ? 'bg-green-900 text-green-200' : 'bg-zinc-800 text-zinc-400'}`}>
            Dr {totalDebit.toFixed(2)} / Cr {totalCredit.toFixed(2)}
          </div>
        </div>
        {lines.map((line, i) => (
          <div key={i} className="flex gap-2 items-center">
            <Select value={line.account_id} onValueChange={(v) => updateLine(i, 'account_id', v)}>
              <SelectTrigger className="flex-1"><SelectValue placeholder="Account" /></SelectTrigger>
              <SelectContent>
                {accounts.map((a) => (
                  <SelectItem key={a.id} value={a.id}>{a.code} {a.name}</SelectItem>
                ))}
              </SelectContent>
            </Select>
            <Input className="w-24" placeholder="Debit" value={line.debit}
              onChange={(e) => updateLine(i, 'debit', e.target.value)} />
            <Input className="w-24" placeholder="Credit" value={line.credit}
              onChange={(e) => updateLine(i, 'credit', e.target.value)} />
            {lines.length > 2 && (
              <Button variant="ghost" size="icon" className="h-8 w-8 shrink-0" onClick={() => removeLine(i)}>
                <Trash2 size={13} />
              </Button>
            )}
          </div>
        ))}
        <Button variant="outline" size="sm" onClick={addLine}><Plus size={13} className="mr-1" />Add Line</Button>
      </div>

      <Button className="w-full" disabled={!valid || loading} onClick={handleSubmit}>
        {loading ? 'Saving…' : 'Create Entry'}
      </Button>
    </div>
  )
}

export function JournalEntriesClient({ entries, accounts, canWrite, canDelete }: Props) {
  const router = useRouter()
  const [createOpen, setCreateOpen] = useState(false)
  const [expanded, setExpanded] = useState<Set<string>>(new Set())

  function toggleExpand(id: string) {
    setExpanded((prev) => {
      const next = new Set(prev)
      next.has(id) ? next.delete(id) : next.add(id)
      return next
    })
  }

  async function handleDelete(id: string) {
    await clientFetchJSON(`/journal-entries/${id}`, { method: 'DELETE' })
    toast.success('Entry deleted')
    router.refresh()
  }

  const totalFor = (entry: Entry, field: 'debit' | 'credit') =>
    entry.lines.reduce((s, l) => s + parseFloat(String(l[field])), 0).toFixed(2)

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Journal Entries</h1>
        {canWrite && (
          <Dialog open={createOpen} onOpenChange={setCreateOpen}>
            <DialogTrigger asChild>
              <Button size="sm"><Plus size={14} className="mr-1" />New Entry</Button>
            </DialogTrigger>
            <DialogContent className="max-w-2xl">
              <DialogHeader><DialogTitle>New Journal Entry</DialogTitle></DialogHeader>
              <NewEntryForm accounts={accounts} onClose={() => setCreateOpen(false)} />
            </DialogContent>
          </Dialog>
        )}
      </div>

      <div className="rounded-lg border border-zinc-800 overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-zinc-900">
            <tr className="border-b border-zinc-800 text-zinc-400 text-left">
              <th className="px-4 py-3 w-6" />
              <th className="px-4 py-3 font-medium">Date</th>
              <th className="px-4 py-3 font-medium">Description</th>
              <th className="px-4 py-3 font-medium">Reference</th>
              <th className="px-4 py-3 font-medium text-right">Debit</th>
              <th className="px-4 py-3 font-medium text-right">Credit</th>
              {canDelete && <th className="px-4 py-3" />}
            </tr>
          </thead>
          <tbody className="divide-y divide-zinc-800 bg-zinc-950">
            {entries.map((e) => (
              <>
                <tr key={e.id} className="hover:bg-zinc-900/50 cursor-pointer" onClick={() => toggleExpand(e.id)}>
                  <td className="px-4 py-3 text-zinc-500">
                    {expanded.has(e.id) ? <ChevronDown size={13} /> : <ChevronRight size={13} />}
                  </td>
                  <td className="px-4 py-3 text-zinc-300">{e.date}</td>
                  <td className="px-4 py-3 text-zinc-200">{e.description}</td>
                  <td className="px-4 py-3 text-zinc-400">{e.reference ?? '—'}</td>
                  <td className="px-4 py-3 text-right text-zinc-300">{totalFor(e, 'debit')}</td>
                  <td className="px-4 py-3 text-right text-zinc-300">{totalFor(e, 'credit')}</td>
                  {canDelete && (
                    <td className="px-4 py-3" onClick={(ev) => ev.stopPropagation()}>
                      <ConfirmDialog
                        title="Delete entry"
                        description="Delete this journal entry? This cannot be undone."
                        onConfirm={() => handleDelete(e.id)}
                        trigger={
                          <Button variant="ghost" size="icon" className="h-7 w-7 text-red-400 hover:text-red-300">
                            <Trash2 size={13} />
                          </Button>
                        }
                      />
                    </td>
                  )}
                </tr>
                {expanded.has(e.id) && e.lines.map((l) => (
                  <tr key={l.id} className="bg-zinc-900/30">
                    <td />
                    <td colSpan={2} className="px-8 py-1.5 text-xs text-zinc-400">
                      {l.account?.code} {l.account?.name}
                    </td>
                    <td />
                    <td className="px-4 py-1.5 text-right text-xs text-zinc-400">
                      {parseFloat(String(l.debit)) > 0 ? parseFloat(String(l.debit)).toFixed(2) : ''}
                    </td>
                    <td className="px-4 py-1.5 text-right text-xs text-zinc-400">
                      {parseFloat(String(l.credit)) > 0 ? parseFloat(String(l.credit)).toFixed(2) : ''}
                    </td>
                    {canDelete && <td />}
                  </tr>
                ))}
              </>
            ))}
            {entries.length === 0 && (
              <tr><td colSpan={7} className="px-4 py-8 text-center text-zinc-500">No entries yet.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
```

- [ ] **Step 4: Verify journal entries page**

Navigate to `http://localhost:3000/journal-entries` — should show the table with expand rows and "New Entry" button.

- [ ] **Step 5: Commit**

```bash
git add frontend/app/api/journal-entries/ frontend/app/\(app\)/journal-entries/
git commit -m "feat: journal entries page with expandable rows and create form"
```

---

## Task 7: Reports Route Handler + All Four Report Pages

**Files:**
- Create: `frontend/app/api/reports/[[...slug]]/route.ts`
- Create: `frontend/app/(app)/reports/income-statement/page.tsx`
- Create: `frontend/app/(app)/reports/balance-sheet/page.tsx`
- Create: `frontend/app/(app)/reports/trial-balance/page.tsx`
- Create: `frontend/app/(app)/reports/cash-flow/page.tsx`

- [ ] **Step 1: Create reports route handler**

Create `frontend/app/api/reports/[[...slug]]/route.ts`:
```typescript
import { NextRequest } from 'next/server'
import { createProxy } from '@/lib/proxy'

type Params = { params: Promise<{ slug?: string[] }> }

export async function GET(req: NextRequest, { params }: Params) {
  return createProxy(req, '/reports', (await params).slug)
}
```

- [ ] **Step 2: Create Income Statement page**

Create `frontend/app/(app)/reports/income-statement/page.tsx`:
```typescript
'use client'
import { useState } from 'react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { ExportButtons } from '@/components/shared/ExportButtons'

function fmt(v: string | number) {
  return Number(v).toLocaleString('en-US', { minimumFractionDigits: 2 })
}

function getCookieValue(name: string) {
  if (typeof document === 'undefined') return ''
  const match = document.cookie.match(new RegExp(`(^| )${name}=([^;]+)`))
  return match ? decodeURIComponent(match[2]) : ''
}

export default function IncomeStatementPage() {
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const [data, setData] = useState<{ revenue: { account_code: string; account_name: string; balance: string }[]; expenses: { account_code: string; account_name: string; balance: string }[]; total_revenue: string; total_expenses: string; net_income: string } | null>(null)
  const [loading, setLoading] = useState(false)

  const role = getCookieValue('user_role')
  const canExport = role === 'admin' || role === 'accountant'

  async function generate() {
    if (!start || !end) { toast.error('Select start and end dates'); return }
    setLoading(true)
    try {
      const res = await fetch(`/api/reports/income-statement?start=${start}&end=${end}`)
      if (!res.ok) { toast.error('Failed to generate report'); return }
      setData(await res.json())
    } catch { toast.error('Could not reach server') }
    finally { setLoading(false) }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Income Statement</h1>
        {data && <ExportButtons reportType="income-statement" params={{ start, end }} canExport={canExport} />}
      </div>

      <Card className="bg-zinc-900 border-zinc-800">
        <CardContent className="pt-6">
          <div className="flex gap-4 items-end">
            <div className="space-y-2">
              <Label>Start Date</Label>
              <Input type="date" value={start} onChange={(e) => setStart(e.target.value)} className="w-44" />
            </div>
            <div className="space-y-2">
              <Label>End Date</Label>
              <Input type="date" value={end} onChange={(e) => setEnd(e.target.value)} className="w-44" />
            </div>
            <Button onClick={generate} disabled={loading}>{loading ? 'Generating…' : 'Generate'}</Button>
          </div>
        </CardContent>
      </Card>

      {data && (
        <div className="space-y-4">
          <Card className="bg-zinc-900 border-zinc-800">
            <CardHeader><CardTitle className="text-base text-green-400">Revenue</CardTitle></CardHeader>
            <CardContent>
              <table className="w-full text-sm">
                <tbody className="divide-y divide-zinc-800">
                  {data.revenue.map((r) => (
                    <tr key={r.account_code}>
                      <td className="py-2 text-zinc-400">{r.account_code} {r.account_name}</td>
                      <td className="py-2 text-right text-zinc-200">${fmt(r.balance)}</td>
                    </tr>
                  ))}
                  <tr className="font-semibold">
                    <td className="py-2 text-zinc-200">Total Revenue</td>
                    <td className="py-2 text-right text-green-400">${fmt(data.total_revenue)}</td>
                  </tr>
                </tbody>
              </table>
            </CardContent>
          </Card>

          <Card className="bg-zinc-900 border-zinc-800">
            <CardHeader><CardTitle className="text-base text-orange-400">Expenses</CardTitle></CardHeader>
            <CardContent>
              <table className="w-full text-sm">
                <tbody className="divide-y divide-zinc-800">
                  {data.expenses.map((r) => (
                    <tr key={r.account_code}>
                      <td className="py-2 text-zinc-400">{r.account_code} {r.account_name}</td>
                      <td className="py-2 text-right text-zinc-200">${fmt(r.balance)}</td>
                    </tr>
                  ))}
                  <tr className="font-semibold">
                    <td className="py-2 text-zinc-200">Total Expenses</td>
                    <td className="py-2 text-right text-orange-400">${fmt(data.total_expenses)}</td>
                  </tr>
                </tbody>
              </table>
            </CardContent>
          </Card>

          <Card className="bg-zinc-900 border-zinc-800">
            <CardContent className="pt-6">
              <div className="flex justify-between items-center">
                <span className="text-lg font-bold">Net Income</span>
                <span className={`text-2xl font-bold ${Number(data.net_income) >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                  ${fmt(data.net_income)}
                </span>
              </div>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  )
}
```

- [ ] **Step 3: Create Balance Sheet page**

Create `frontend/app/(app)/reports/balance-sheet/page.tsx`:
```typescript
'use client'
import { useState } from 'react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { ExportButtons } from '@/components/shared/ExportButtons'

function fmt(v: string | number) {
  return Number(v).toLocaleString('en-US', { minimumFractionDigits: 2 })
}

function getCookieValue(name: string) {
  if (typeof document === 'undefined') return ''
  const match = document.cookie.match(new RegExp(`(^| )${name}=([^;]+)`))
  return match ? decodeURIComponent(match[2]) : ''
}

interface AccountBalance { account_code: string; account_name: string; balance: string }
interface BSData {
  as_of: string
  assets: AccountBalance[]; liabilities: AccountBalance[]; equity: AccountBalance[]
  total_assets: string; total_liabilities: string; total_equity: string
}

function Section({ title, rows, total, color }: { title: string; rows: AccountBalance[]; total: string; color: string }) {
  return (
    <Card className="bg-zinc-900 border-zinc-800">
      <CardHeader><CardTitle className={`text-base ${color}`}>{title}</CardTitle></CardHeader>
      <CardContent>
        <table className="w-full text-sm">
          <tbody className="divide-y divide-zinc-800">
            {rows.map((r) => (
              <tr key={r.account_code}>
                <td className="py-2 text-zinc-400">{r.account_code} {r.account_name}</td>
                <td className="py-2 text-right text-zinc-200">${fmt(r.balance)}</td>
              </tr>
            ))}
            <tr className="font-semibold">
              <td className="py-2 text-zinc-200">Total {title}</td>
              <td className={`py-2 text-right ${color}`}>${fmt(total)}</td>
            </tr>
          </tbody>
        </table>
      </CardContent>
    </Card>
  )
}

export default function BalanceSheetPage() {
  const [asOf, setAsOf] = useState('')
  const [data, setData] = useState<BSData | null>(null)
  const [loading, setLoading] = useState(false)

  const role = getCookieValue('user_role')
  const canExport = role === 'admin' || role === 'accountant'

  async function generate() {
    if (!asOf) { toast.error('Select a date'); return }
    setLoading(true)
    try {
      const res = await fetch(`/api/reports/balance-sheet?date=${asOf}`)
      if (!res.ok) { toast.error('Failed to generate report'); return }
      setData(await res.json())
    } catch { toast.error('Could not reach server') }
    finally { setLoading(false) }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Balance Sheet</h1>
        {data && <ExportButtons reportType="balance-sheet" params={{ date: asOf }} canExport={canExport} />}
      </div>

      <Card className="bg-zinc-900 border-zinc-800">
        <CardContent className="pt-6">
          <div className="flex gap-4 items-end">
            <div className="space-y-2">
              <Label>As of Date</Label>
              <Input type="date" value={asOf} onChange={(e) => setAsOf(e.target.value)} className="w-44" />
            </div>
            <Button onClick={generate} disabled={loading}>{loading ? 'Generating…' : 'Generate'}</Button>
          </div>
        </CardContent>
      </Card>

      {data && (
        <div className="space-y-4">
          <Section title="Assets" rows={data.assets} total={data.total_assets} color="text-blue-400" />
          <Section title="Liabilities" rows={data.liabilities} total={data.total_liabilities} color="text-red-400" />
          <Section title="Equity" rows={data.equity} total={data.total_equity} color="text-purple-400" />
        </div>
      )}
    </div>
  )
}
```

- [ ] **Step 4: Create Trial Balance page**

Create `frontend/app/(app)/reports/trial-balance/page.tsx`:
```typescript
'use client'
import { useState } from 'react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Card, CardContent } from '@/components/ui/card'
import { ExportButtons } from '@/components/shared/ExportButtons'

function fmt(v: string | number) {
  return Number(v).toLocaleString('en-US', { minimumFractionDigits: 2 })
}

function getCookieValue(name: string) {
  if (typeof document === 'undefined') return ''
  const match = document.cookie.match(new RegExp(`(^| )${name}=([^;]+)`))
  return match ? decodeURIComponent(match[2]) : ''
}

interface TBRow { account_code: string; account_name: string; total_debit: string; total_credit: string }
interface TBData { start: string; end: string; rows: TBRow[]; total_debit: string; total_credit: string }

export default function TrialBalancePage() {
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const [data, setData] = useState<TBData | null>(null)
  const [loading, setLoading] = useState(false)

  const role = getCookieValue('user_role')
  const canExport = role === 'admin' || role === 'accountant'

  async function generate() {
    if (!start || !end) { toast.error('Select start and end dates'); return }
    setLoading(true)
    try {
      const res = await fetch(`/api/reports/trial-balance?start=${start}&end=${end}`)
      if (!res.ok) { toast.error('Failed to generate report'); return }
      setData(await res.json())
    } catch { toast.error('Could not reach server') }
    finally { setLoading(false) }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Trial Balance</h1>
        {data && <ExportButtons reportType="trial-balance" params={{ start, end }} canExport={canExport} />}
      </div>

      <Card className="bg-zinc-900 border-zinc-800">
        <CardContent className="pt-6">
          <div className="flex gap-4 items-end">
            <div className="space-y-2">
              <Label>Start Date</Label>
              <Input type="date" value={start} onChange={(e) => setStart(e.target.value)} className="w-44" />
            </div>
            <div className="space-y-2">
              <Label>End Date</Label>
              <Input type="date" value={end} onChange={(e) => setEnd(e.target.value)} className="w-44" />
            </div>
            <Button onClick={generate} disabled={loading}>{loading ? 'Generating…' : 'Generate'}</Button>
          </div>
        </CardContent>
      </Card>

      {data && (
        <Card className="bg-zinc-900 border-zinc-800">
          <CardContent className="pt-6">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-zinc-800 text-zinc-400 text-left">
                  <th className="pb-2 font-medium">Code</th>
                  <th className="pb-2 font-medium">Account</th>
                  <th className="pb-2 font-medium text-right">Debit</th>
                  <th className="pb-2 font-medium text-right">Credit</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-800">
                {data.rows.map((r) => (
                  <tr key={r.account_code}>
                    <td className="py-2 text-zinc-400 font-mono">{r.account_code}</td>
                    <td className="py-2 text-zinc-300">{r.account_name}</td>
                    <td className="py-2 text-right text-zinc-300">
                      {Number(r.total_debit) > 0 ? `$${fmt(r.total_debit)}` : ''}
                    </td>
                    <td className="py-2 text-right text-zinc-300">
                      {Number(r.total_credit) > 0 ? `$${fmt(r.total_credit)}` : ''}
                    </td>
                  </tr>
                ))}
              </tbody>
              <tfoot>
                <tr className="border-t-2 border-zinc-700 font-bold">
                  <td colSpan={2} className="pt-3 text-zinc-200">Totals</td>
                  <td className="pt-3 text-right text-blue-400">${fmt(data.total_debit)}</td>
                  <td className="pt-3 text-right text-blue-400">${fmt(data.total_credit)}</td>
                </tr>
              </tfoot>
            </table>
          </CardContent>
        </Card>
      )}
    </div>
  )
}
```

- [ ] **Step 5: Create Cash Flow page**

Create `frontend/app/(app)/reports/cash-flow/page.tsx`:
```typescript
'use client'
import { useState } from 'react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { ExportButtons } from '@/components/shared/ExportButtons'

function fmt(v: string | number) {
  return Number(v).toLocaleString('en-US', { minimumFractionDigits: 2 })
}

function getCookieValue(name: string) {
  if (typeof document === 'undefined') return ''
  const match = document.cookie.match(new RegExp(`(^| )${name}=([^;]+)`))
  return match ? decodeURIComponent(match[2]) : ''
}

interface CFRow { account_code: string; account_name: string; net_amount: string }
interface CFSection { category: string; rows: CFRow[]; total: string }
interface CFData { start: string; end: string; operating: CFSection; investing: CFSection; financing: CFSection; net_change: string }

const SECTION_COLORS: Record<string, string> = {
  OPERATING: 'text-green-400', INVESTING: 'text-blue-400', FINANCING: 'text-purple-400',
}

export default function CashFlowPage() {
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const [data, setData] = useState<CFData | null>(null)
  const [loading, setLoading] = useState(false)

  const role = getCookieValue('user_role')
  const canExport = role === 'admin' || role === 'accountant'

  async function generate() {
    if (!start || !end) { toast.error('Select start and end dates'); return }
    setLoading(true)
    try {
      const res = await fetch(`/api/reports/cash-flow?start=${start}&end=${end}`)
      if (!res.ok) { toast.error('Failed to generate report'); return }
      setData(await res.json())
    } catch { toast.error('Could not reach server') }
    finally { setLoading(false) }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Cash Flow Statement</h1>
        {data && <ExportButtons reportType="cash-flow" params={{ start, end }} canExport={canExport} />}
      </div>

      <Card className="bg-zinc-900 border-zinc-800">
        <CardContent className="pt-6">
          <div className="flex gap-4 items-end">
            <div className="space-y-2">
              <Label>Start Date</Label>
              <Input type="date" value={start} onChange={(e) => setStart(e.target.value)} className="w-44" />
            </div>
            <div className="space-y-2">
              <Label>End Date</Label>
              <Input type="date" value={end} onChange={(e) => setEnd(e.target.value)} className="w-44" />
            </div>
            <Button onClick={generate} disabled={loading}>{loading ? 'Generating…' : 'Generate'}</Button>
          </div>
        </CardContent>
      </Card>

      {data && (
        <div className="space-y-4">
          {[data.operating, data.investing, data.financing].map((section) => (
            <Card key={section.category} className="bg-zinc-900 border-zinc-800">
              <CardHeader>
                <CardTitle className={`text-base ${SECTION_COLORS[section.category]}`}>
                  {section.category.charAt(0) + section.category.slice(1).toLowerCase()} Activities
                </CardTitle>
              </CardHeader>
              <CardContent>
                <table className="w-full text-sm">
                  <tbody className="divide-y divide-zinc-800">
                    {section.rows.length === 0 && (
                      <tr><td colSpan={2} className="py-2 text-zinc-500 text-xs">No activity</td></tr>
                    )}
                    {section.rows.map((r) => (
                      <tr key={r.account_code}>
                        <td className="py-2 text-zinc-400">{r.account_code} {r.account_name}</td>
                        <td className="py-2 text-right text-zinc-200">${fmt(r.net_amount)}</td>
                      </tr>
                    ))}
                    <tr className="font-semibold">
                      <td className="py-2 text-zinc-200">Net {section.category.charAt(0) + section.category.slice(1).toLowerCase()}</td>
                      <td className={`py-2 text-right ${SECTION_COLORS[section.category]}`}>${fmt(section.total)}</td>
                    </tr>
                  </tbody>
                </table>
              </CardContent>
            </Card>
          ))}
          <Card className="bg-zinc-900 border-zinc-800">
            <CardContent className="pt-6">
              <div className="flex justify-between items-center">
                <span className="text-lg font-bold">Net Change in Cash</span>
                <span className={`text-2xl font-bold ${Number(data.net_change) >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                  ${fmt(data.net_change)}
                </span>
              </div>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  )
}
```

- [ ] **Step 6: Verify all report pages**

Navigate to each report page, enter dates, click Generate. Verify data renders. Click PDF/Excel export (as admin) — browser should download the file.

- [ ] **Step 7: Commit**

```bash
git add frontend/app/api/reports/ frontend/app/\(app\)/reports/
git commit -m "feat: all four report pages with generate and export"
```

---

## Task 8: Users Page

**Files:**
- Create: `frontend/app/api/users/[[...slug]]/route.ts`
- Create: `frontend/app/(app)/users/page.tsx`
- Create: `frontend/app/(app)/users/UsersClient.tsx`

- [ ] **Step 1: Create users route handler**

Create `frontend/app/api/users/[[...slug]]/route.ts`:
```typescript
import { NextRequest } from 'next/server'
import { createProxy } from '@/lib/proxy'

type Params = { params: Promise<{ slug?: string[] }> }

export async function GET(req: NextRequest, { params }: Params) {
  return createProxy(req, '/users', (await params).slug)
}
export async function POST(req: NextRequest, { params }: Params) {
  return createProxy(req, '/users', (await params).slug)
}
export async function PATCH(req: NextRequest, { params }: Params) {
  return createProxy(req, '/users', (await params).slug)
}
export async function DELETE(req: NextRequest, { params }: Params) {
  return createProxy(req, '/users', (await params).slug)
}
```

- [ ] **Step 2: Create users server page**

Create `frontend/app/(app)/users/page.tsx`:
```typescript
import { cookies } from 'next/headers'
import { getRole, isAdmin } from '@/lib/auth'
import { UsersClient } from './UsersClient'

async function getUsers() {
  const cookieStore = await cookies()
  const token = cookieStore.get('access_token')?.value
  const res = await fetch(`${process.env.FASTAPI_URL}/api/v1/users`, {
    headers: { Authorization: `Bearer ${token}` },
    cache: 'no-store',
  })
  if (!res.ok) return []
  return res.json()
}

export default async function UsersPage() {
  const role = await getRole()

  if (!isAdmin(role)) {
    return (
      <div className="flex items-center justify-center h-64">
        <p className="text-zinc-400">You don't have permission to view this page.</p>
      </div>
    )
  }

  const users = await getUsers()
  return <UsersClient users={users} />
}
```

- [ ] **Step 3: Create users client component**

Create `frontend/app/(app)/users/UsersClient.tsx`:
```typescript
'use client'
import { useState } from 'react'
import { useRouter } from 'next/navigation'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Badge } from '@/components/ui/badge'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from '@/components/ui/dialog'
import { ConfirmDialog } from '@/components/shared/ConfirmDialog'
import { clientFetchJSON } from '@/lib/api'
import { Plus, Trash2, Pencil } from 'lucide-react'

interface User { id: string; email: string; role: string; is_active: boolean }

const ROLE_COLORS: Record<string, string> = {
  admin: 'bg-red-900 text-red-200',
  accountant: 'bg-blue-900 text-blue-200',
  viewer: 'bg-zinc-800 text-zinc-300',
}

const ROLES = ['admin', 'accountant', 'viewer']

export function UsersClient({ users }: { users: User[] }) {
  const router = useRouter()
  const [createOpen, setCreateOpen] = useState(false)
  const [editUser, setEditUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(false)

  // Create form state
  const [newEmail, setNewEmail] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [newRole, setNewRole] = useState('viewer')

  async function handleCreate() {
    setLoading(true)
    try {
      await clientFetchJSON('/users', {
        method: 'POST',
        body: JSON.stringify({ email: newEmail, password: newPassword, role: newRole }),
      })
      toast.success('User created')
      setCreateOpen(false)
      setNewEmail(''); setNewPassword(''); setNewRole('viewer')
      router.refresh()
    } catch (e: unknown) {
      toast.error(e instanceof Error ? e.message : 'Failed to create user')
    } finally {
      setLoading(false)
    }
  }

  async function handleEditRole(role: string) {
    if (!editUser) return
    setLoading(true)
    try {
      await clientFetchJSON(`/users/${editUser.id}`, { method: 'PATCH', body: JSON.stringify({ role }) })
      toast.success('Role updated')
      setEditUser(null)
      router.refresh()
    } catch (e: unknown) {
      toast.error(e instanceof Error ? e.message : 'Failed to update role')
    } finally {
      setLoading(false)
    }
  }

  async function handleDelete(id: string) {
    await clientFetchJSON(`/users/${id}`, { method: 'DELETE' })
    toast.success('User deleted')
    router.refresh()
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Users</h1>
        <Dialog open={createOpen} onOpenChange={setCreateOpen}>
          <DialogTrigger asChild>
            <Button size="sm"><Plus size={14} className="mr-1" />New User</Button>
          </DialogTrigger>
          <DialogContent>
            <DialogHeader><DialogTitle>Create User</DialogTitle></DialogHeader>
            <div className="space-y-4">
              <div className="space-y-2">
                <Label>Email</Label>
                <Input type="email" value={newEmail} onChange={(e) => setNewEmail(e.target.value)} />
              </div>
              <div className="space-y-2">
                <Label>Password</Label>
                <Input type="password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} />
              </div>
              <div className="space-y-2">
                <Label>Role</Label>
                <Select value={newRole} onValueChange={setNewRole}>
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>
                    {ROLES.map((r) => <SelectItem key={r} value={r}>{r}</SelectItem>)}
                  </SelectContent>
                </Select>
              </div>
              <Button className="w-full" disabled={loading || !newEmail || !newPassword} onClick={handleCreate}>
                {loading ? 'Creating…' : 'Create User'}
              </Button>
            </div>
          </DialogContent>
        </Dialog>
      </div>

      <div className="rounded-lg border border-zinc-800 overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-zinc-900">
            <tr className="border-b border-zinc-800 text-zinc-400 text-left">
              <th className="px-4 py-3 font-medium">Email</th>
              <th className="px-4 py-3 font-medium">Role</th>
              <th className="px-4 py-3 font-medium">Status</th>
              <th className="px-4 py-3" />
            </tr>
          </thead>
          <tbody className="divide-y divide-zinc-800 bg-zinc-950">
            {users.map((u) => (
              <tr key={u.id} className="hover:bg-zinc-900/50">
                <td className="px-4 py-3 text-zinc-200">{u.email}</td>
                <td className="px-4 py-3">
                  <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${ROLE_COLORS[u.role] ?? ''}`}>
                    {u.role}
                  </span>
                </td>
                <td className="px-4 py-3">
                  <Badge variant={u.is_active ? 'default' : 'secondary'}>
                    {u.is_active ? 'Active' : 'Inactive'}
                  </Badge>
                </td>
                <td className="px-4 py-3">
                  <div className="flex gap-2 justify-end">
                    <Button variant="ghost" size="icon" className="h-7 w-7" onClick={() => setEditUser(u)}>
                      <Pencil size={13} />
                    </Button>
                    <ConfirmDialog
                      title="Delete user"
                      description={`Delete ${u.email}? This cannot be undone.`}
                      onConfirm={() => handleDelete(u.id)}
                      trigger={
                        <Button variant="ghost" size="icon" className="h-7 w-7 text-red-400 hover:text-red-300">
                          <Trash2 size={13} />
                        </Button>
                      }
                    />
                  </div>
                </td>
              </tr>
            ))}
            {users.length === 0 && (
              <tr><td colSpan={4} className="px-4 py-8 text-center text-zinc-500">No users.</td></tr>
            )}
          </tbody>
        </table>
      </div>

      {/* Edit role dialog */}
      <Dialog open={!!editUser} onOpenChange={(o) => !o && setEditUser(null)}>
        <DialogContent>
          <DialogHeader><DialogTitle>Edit Role — {editUser?.email}</DialogTitle></DialogHeader>
          <div className="space-y-4">
            <div className="space-y-2">
              <Label>Role</Label>
              <Select defaultValue={editUser?.role} onValueChange={handleEditRole}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  {ROLES.map((r) => <SelectItem key={r} value={r}>{r}</SelectItem>)}
                </SelectContent>
              </Select>
            </div>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  )
}
```

- [ ] **Step 4: Verify users page**

Log in as admin, navigate to `http://localhost:3000/users` — should show users table with create/edit/delete. Log in as accountant/viewer — should see "You don't have permission" message.

- [ ] **Step 5: Commit**

```bash
git add frontend/app/api/users/ frontend/app/\(app\)/users/
git commit -m "feat: user management page (admin only)"
```

---

## Task 9: Remove Default Next.js Pages + Final Polish

**Files:**
- Delete: `frontend/app/page.tsx` (default Next.js page, replaced by `(app)/page.tsx`)
- Modify: `frontend/app/globals.css` (remove default styles)
- Modify: `frontend/next.config.ts`

- [ ] **Step 1: Clean up default files**

The `create-next-app` scaffold creates a default `app/page.tsx` that conflicts with the route group structure. Check if it exists and remove it:
```bash
ls frontend/app/page.tsx 2>/dev/null && rm frontend/app/page.tsx || echo "not found"
```
Also remove the default page content from `globals.css` (keep only Tailwind directives):

Replace `frontend/app/globals.css` content — keep only:
```css
@tailwind base;
@tailwind components;
@tailwind utilities;
```

- [ ] **Step 2: Update next.config.ts**

Replace `frontend/next.config.ts`:
```typescript
import type { NextConfig } from 'next'

const nextConfig: NextConfig = {
  // Suppress hydration warnings from browser extensions
  reactStrictMode: true,
}

export default nextConfig
```

- [ ] **Step 3: Fix proxy.ts for Next.js 15 cookies API**

In Next.js 14 the cookies() API is sync, but in 14.2+ it may return a promise depending on the version installed. Verify `lib/proxy.ts` uses `await cookies()` consistently (it already does from Task 1 Step 5 — just confirm).

- [ ] **Step 4: Run full dev build check**

```bash
cd frontend && npm run build 2>&1
```
Expected: build completes with no errors. Fix any TypeScript errors before proceeding.

- [ ] **Step 5: End-to-end smoke test**

Start backend and frontend:
```bash
# Terminal 1
cd backend && .venv\Scripts\python -m uvicorn app.main:app --reload --port 8000

# Terminal 2
cd frontend && npm run dev
```

Run through the full flow:
1. Open `http://localhost:3000` → redirects to `/login`
2. Login with admin credentials → redirects to `/` (dashboard)
3. Navigate to Accounts → create an account
4. Navigate to Journal Entries → create a balanced entry
5. Navigate to Reports → Income Statement, select dates, Generate → see data, download PDF
6. Navigate to Users (as admin) → see users list
7. Click Logout → redirects to `/login`

- [ ] **Step 6: Final commit**

```bash
git add frontend/
git commit -m "feat: frontend complete — all pages, auth, reports, exports"
```

---

## Self-Review Notes

**Spec coverage check:**
- ✅ Login page with inline error
- ✅ Dashboard with 4 KPI cards + recent entries
- ✅ Accounts CRUD with type badges + role-gated actions
- ✅ Journal entries with expandable rows + balanced entry form
- ✅ All 4 reports with date filters + PDF/Excel export
- ✅ Users page admin-only with create/edit role/delete
- ✅ Sidebar with collapsible reports, admin-only Users link
- ✅ Topbar with email, role badge, logout
- ✅ httpOnly cookie auth via route handlers
- ✅ middleware.ts protecting (app)/* routes
- ✅ `lib/proxy.ts` handles 401 cookie clearing + binary export streaming
- ✅ Toast notifications via sonner
- ✅ Role-based UI (canWrite, isAdmin)

**Type consistency check:**
- `createProxy(req, basePath, slug?)` — consistent across all route handlers
- `clientFetchJSON<T>()` — used in all client components
- `canWrite(role)` / `isAdmin(role)` — defined in `lib/auth.ts`, used in pages
- `ExportButtons` props: `reportType`, `params`, `canExport` — consistent across all report pages
- `ConfirmDialog` props: `title`, `description`, `onConfirm`, `trigger` — consistent
