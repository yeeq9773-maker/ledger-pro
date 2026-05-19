import { Sidebar } from '@/components/sidebar'
import { UserNav } from '@/components/user-nav'
import { getRole, getEmail } from '@/lib/auth'

export default async function DashboardLayout({ children }: { children: React.ReactNode }) {
  const role = await getRole()
  const email = await getEmail()

  return (
    <div className="flex h-screen overflow-hidden">
      <Sidebar role={role} />
      <div className="flex-1 flex flex-col overflow-hidden">
        <header className="h-14 border-b border-border flex items-center justify-end px-6 shrink-0">
          <UserNav email={email} role={role} />
        </header>
        <main className="flex-1 overflow-y-auto p-6">{children}</main>
      </div>
    </div>
  )
}
