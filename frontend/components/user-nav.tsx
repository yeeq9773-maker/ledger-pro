'use client'

import { useRouter } from 'next/navigation'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { LogOut } from 'lucide-react'
import { Badge } from '@/components/ui/badge'

export function UserNav({ email, role }: { email?: string; role?: string }) {
  const router = useRouter()

  async function handleLogout() {
    await fetch('/api/auth/logout', { method: 'POST' })
    router.push('/login')
    router.refresh()
    toast.success('Signed out')
  }

  return (
    <div className="flex items-center gap-3">
      <div className="flex items-center gap-2 text-sm">
        <span className="text-muted-foreground">{email}</span>
        {role && (
          <Badge variant="outline" className="capitalize text-xs">
            {role}
          </Badge>
        )}
      </div>
      <Button variant="ghost" size="icon" onClick={handleLogout} title="Sign out">
        <LogOut className="h-4 w-4" />
      </Button>
    </div>
  )
}
