import { serverFetchJSON } from '@/lib/api'
import { getToken } from '@/lib/auth'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { TrendingUp, TrendingDown, DollarSign, Activity } from 'lucide-react'

interface RecentEntry {
  id: string
  date: string
  description: string
  reference: string | null
}

interface DashboardData {
  total_assets: number
  total_liabilities: number
  equity: number
  net_income_current_month: number
  recent_entries: RecentEntry[]
}

function fmt(n: number) {
  return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(n)
}

export default async function DashboardPage() {
  const token = await getToken()
  let data: DashboardData | null = null

  if (token) {
    try {
      data = await serverFetchJSON<DashboardData>('/dashboard', token)
    } catch {}
  }

  if (!data) {
    return (
      <div>
        <h1 className="text-2xl font-semibold mb-6">Dashboard</h1>
        <p className="text-muted-foreground">Could not load dashboard data. Make sure the backend is running.</p>
      </div>
    )
  }

  const stats = [
    { label: 'Total Assets', value: fmt(data.total_assets), icon: DollarSign },
    { label: 'Total Liabilities', value: fmt(data.total_liabilities), icon: TrendingDown },
    { label: 'Equity', value: fmt(data.equity), icon: TrendingUp },
    { label: 'Net Income (Month)', value: fmt(data.net_income_current_month), icon: Activity },
  ]

  return (
    <div>
      <h1 className="text-2xl font-semibold mb-6">Dashboard</h1>
      <div className="grid grid-cols-2 gap-4 xl:grid-cols-4 mb-8">
        {stats.map(({ label, value, icon: Icon }) => (
          <Card key={label}>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">{label}</CardTitle>
              <Icon className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <p className="text-2xl font-bold">{value}</p>
            </CardContent>
          </Card>
        ))}
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Recent Journal Entries</CardTitle>
        </CardHeader>
        <CardContent>
          {data.recent_entries.length === 0 ? (
            <p className="text-sm text-muted-foreground">No entries yet.</p>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-left text-muted-foreground">
                  <th className="pb-2 pr-4 font-medium">Date</th>
                  <th className="pb-2 pr-4 font-medium">Description</th>
                  <th className="pb-2 font-medium">Reference</th>
                </tr>
              </thead>
              <tbody>
                {data.recent_entries.map((entry) => (
                  <tr key={entry.id} className="border-b border-border/50 last:border-0">
                    <td className="py-2 pr-4 text-muted-foreground">{entry.date}</td>
                    <td className="py-2 pr-4">{entry.description}</td>
                    <td className="py-2 text-muted-foreground">{entry.reference ?? '—'}</td>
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
