'use client'

import { useState } from 'react'
import { toast } from 'sonner'
import { clientFetchJSON, ApiError } from '@/lib/api'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Separator } from '@/components/ui/separator'
import { Download } from 'lucide-react'

type ReportTab = 'balance-sheet' | 'income-statement' | 'trial-balance' | 'cash-flow'

interface AccountBalance { account_code: string; account_name: string; balance: number }
interface TrialRow { account_code: string; account_name: string; total_debit: number; total_credit: number }
interface CashRow { account_code: string; account_name: string; net_amount: number }
interface CashSection { rows: CashRow[]; total: number }

interface BalanceSheetData {
  assets: AccountBalance[]; liabilities: AccountBalance[]; equity: AccountBalance[]
  total_assets: number; total_liabilities: number; total_equity: number
}
interface IncomeData {
  revenue: AccountBalance[]; expenses: AccountBalance[]
  total_revenue: number; total_expenses: number; net_income: number
}
interface TrialData { rows: TrialRow[]; total_debit: number; total_credit: number }
interface CashFlowData { operating: CashSection; investing: CashSection; financing: CashSection; net_change: number }

type ReportData = BalanceSheetData | IncomeData | TrialData | CashFlowData

function fmt(n: number) {
  return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(n)
}

function today() { return new Date().toISOString().split('T')[0] }
function monthStart() {
  const d = new Date(); d.setDate(1)
  return d.toISOString().split('T')[0]
}

interface Col { key: string; label: string; money?: boolean }

function SectionTable<T extends Record<string, unknown>>({ title, rows, cols }: { title: string; rows: T[]; cols: Col[] }) {
  if (!rows?.length) return null
  return (
    <div className="mb-4">
      {title && <p className="text-xs font-medium text-muted-foreground uppercase tracking-wide mb-2">{title}</p>}
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-border text-muted-foreground">
            {cols.map((c) => <th key={c.key} className={`pb-1.5 font-medium ${c.money ? 'text-right' : 'text-left'}`}>{c.label}</th>)}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i} className="border-b border-border/40 last:border-0">
              {cols.map((c) => (
                <td key={c.key} className={`py-1.5 ${c.money ? 'text-right tabular-nums' : ''}`}>
                  {c.money ? fmt(row[c.key] as number) : String(row[c.key])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default function ReportsPage() {
  const [tab, setTab] = useState<ReportTab>('balance-sheet')
  const [dateParam, setDateParam] = useState(today())
  const [startParam, setStartParam] = useState(monthStart())
  const [endParam, setEndParam] = useState(today())
  const [data, setData] = useState<ReportData | null>(null)
  const [loading, setLoading] = useState(false)

  const tabs: { id: ReportTab; label: string }[] = [
    { id: 'balance-sheet', label: 'Balance Sheet' },
    { id: 'income-statement', label: 'Income Statement' },
    { id: 'trial-balance', label: 'Trial Balance' },
    { id: 'cash-flow', label: 'Cash Flow' },
  ]

  const needsDate = tab === 'balance-sheet'

  async function handleRun() {
    setLoading(true)
    setData(null)
    try {
      let path = `/reports/${tab}`
      if (needsDate) path += `?date=${dateParam}`
      else path += `?start=${startParam}&end=${endParam}`
      const result = await clientFetchJSON<ReportData>(path)
      setData(result)
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : 'Report failed')
    } finally {
      setLoading(false)
    }
  }

  function handleExport(format: 'pdf' | 'excel') {
    let url = `/api/reports/${tab}/export?format=${format}`
    if (needsDate) url += `&date=${dateParam}`
    else url += `&start=${startParam}&end=${endParam}`
    window.open(url, '_blank')
  }

  const cols2: Col[] = [{ key: 'account_code', label: 'Code' }, { key: 'account_name', label: 'Account' }, { key: 'balance', label: 'Balance', money: true }]

  function renderReport() {
    if (!data) return null

    if (tab === 'balance-sheet') {
      const d = data as BalanceSheetData
      return (
        <div>
          <SectionTable title="Assets" rows={d.assets as unknown as Record<string, unknown>[]} cols={cols2} />
          <div className="flex justify-between text-sm font-semibold py-2 border-b border-border mb-4">
            <span>Total Assets</span><span>{fmt(d.total_assets)}</span>
          </div>
          <SectionTable title="Liabilities" rows={d.liabilities as unknown as Record<string, unknown>[]} cols={cols2} />
          <div className="flex justify-between text-sm font-semibold py-2 border-b border-border mb-4">
            <span>Total Liabilities</span><span>{fmt(d.total_liabilities)}</span>
          </div>
          <SectionTable title="Equity" rows={d.equity as unknown as Record<string, unknown>[]} cols={cols2} />
          <div className="flex justify-between text-sm font-semibold py-2">
            <span>Total Equity</span><span>{fmt(d.total_equity)}</span>
          </div>
        </div>
      )
    }

    if (tab === 'income-statement') {
      const d = data as IncomeData
      return (
        <div>
          <SectionTable title="Revenue" rows={d.revenue as unknown as Record<string, unknown>[]} cols={cols2} />
          <div className="flex justify-between text-sm font-semibold py-2 border-b border-border mb-4">
            <span>Total Revenue</span><span>{fmt(d.total_revenue)}</span>
          </div>
          <SectionTable title="Expenses" rows={d.expenses as unknown as Record<string, unknown>[]} cols={cols2} />
          <div className="flex justify-between text-sm font-semibold py-2 border-b border-border mb-4">
            <span>Total Expenses</span><span>{fmt(d.total_expenses)}</span>
          </div>
          <div className="flex justify-between text-base font-bold py-2">
            <span>Net Income</span>
            <span className={d.net_income >= 0 ? 'text-green-400' : 'text-red-400'}>{fmt(d.net_income)}</span>
          </div>
        </div>
      )
    }

    if (tab === 'trial-balance') {
      const d = data as TrialData
      const trialCols: Col[] = [
        { key: 'account_code', label: 'Code' },
        { key: 'account_name', label: 'Account' },
        { key: 'total_debit', label: 'Debit', money: true },
        { key: 'total_credit', label: 'Credit', money: true },
      ]
      return (
        <div>
          <SectionTable title="" rows={d.rows as unknown as Record<string, unknown>[]} cols={trialCols} />
          <div className="flex justify-end gap-16 text-sm font-semibold pt-2 border-t border-border">
            <span>Totals: {fmt(d.total_debit)}</span>
            <span>{fmt(d.total_credit)}</span>
          </div>
        </div>
      )
    }

    if (tab === 'cash-flow') {
      const d = data as CashFlowData
      const secCols: Col[] = [{ key: 'account_code', label: 'Code' }, { key: 'account_name', label: 'Account' }, { key: 'net_amount', label: 'Amount', money: true }]
      return (
        <div>
          <SectionTable title="Operating Activities" rows={(d.operating?.rows ?? []) as unknown as Record<string, unknown>[]} cols={secCols} />
          <div className="flex justify-between text-sm font-semibold py-2 border-b border-border mb-4">
            <span>Operating Total</span><span>{fmt(d.operating?.total ?? 0)}</span>
          </div>
          <SectionTable title="Investing Activities" rows={(d.investing?.rows ?? []) as unknown as Record<string, unknown>[]} cols={secCols} />
          <div className="flex justify-between text-sm font-semibold py-2 border-b border-border mb-4">
            <span>Investing Total</span><span>{fmt(d.investing?.total ?? 0)}</span>
          </div>
          <SectionTable title="Financing Activities" rows={(d.financing?.rows ?? []) as unknown as Record<string, unknown>[]} cols={secCols} />
          <div className="flex justify-between text-sm font-semibold py-2 border-b border-border mb-4">
            <span>Financing Total</span><span>{fmt(d.financing?.total ?? 0)}</span>
          </div>
          <div className="flex justify-between text-base font-bold py-2">
            <span>Net Change in Cash</span><span>{fmt(d.net_change)}</span>
          </div>
        </div>
      )
    }

    return null
  }

  return (
    <div>
      <h1 className="text-2xl font-semibold mb-6">Financial Reports</h1>

      <div className="flex gap-1 mb-6 border-b border-border">
        {tabs.map((t) => (
          <button
            key={t.id}
            onClick={() => { setTab(t.id); setData(null) }}
            className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${tab === t.id ? 'border-primary text-foreground' : 'border-transparent text-muted-foreground hover:text-foreground'}`}
          >
            {t.label}
          </button>
        ))}
      </div>

      <div className="flex flex-wrap items-end gap-4 mb-6">
        {needsDate ? (
          <div className="space-y-1">
            <Label>As of Date</Label>
            <Input type="date" className="w-40" value={dateParam} onChange={(e) => setDateParam(e.target.value)} />
          </div>
        ) : (
          <>
            <div className="space-y-1">
              <Label>Start Date</Label>
              <Input type="date" className="w-40" value={startParam} onChange={(e) => setStartParam(e.target.value)} />
            </div>
            <div className="space-y-1">
              <Label>End Date</Label>
              <Input type="date" className="w-40" value={endParam} onChange={(e) => setEndParam(e.target.value)} />
            </div>
          </>
        )}
        <Button onClick={handleRun} disabled={loading}>{loading ? 'Running…' : 'Run Report'}</Button>
        {data && (
          <>
            <Button variant="outline" size="sm" onClick={() => handleExport('pdf')}>
              <Download className="h-4 w-4 mr-1" /> PDF
            </Button>
            <Button variant="outline" size="sm" onClick={() => handleExport('excel')}>
              <Download className="h-4 w-4 mr-1" /> Excel
            </Button>
          </>
        )}
      </div>

      {data && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">{tabs.find((t) => t.id === tab)?.label}</CardTitle>
          </CardHeader>
          <Separator />
          <CardContent className="pt-4">{renderReport()}</CardContent>
        </Card>
      )}

      {!data && !loading && (
        <p className="text-muted-foreground text-sm">Select dates and click &ldquo;Run Report&rdquo; to generate a report.</p>
      )}
    </div>
  )
}
