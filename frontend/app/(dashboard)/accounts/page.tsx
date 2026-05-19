'use client'

import { useEffect, useState } from 'react'
import { toast } from 'sonner'
import { clientFetchJSON, clientFetch, ApiError } from '@/lib/api'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Card, CardContent } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Plus, Pencil, Trash2 } from 'lucide-react'

interface Account {
  id: string
  code: string
  name: string
  type: string
  cash_flow_category: string | null
  description: string | null
  is_active: boolean
}

const ACCOUNT_TYPES = ['ASSET', 'LIABILITY', 'EQUITY', 'REVENUE', 'EXPENSE']
const CASH_FLOW_CATS = ['OPERATING', 'INVESTING', 'FINANCING']
const TYPE_COLORS: Record<string, string> = {
  ASSET: 'bg-blue-500/10 text-blue-400 border-blue-500/20',
  LIABILITY: 'bg-red-500/10 text-red-400 border-red-500/20',
  EQUITY: 'bg-purple-500/10 text-purple-400 border-purple-500/20',
  REVENUE: 'bg-green-500/10 text-green-400 border-green-500/20',
  EXPENSE: 'bg-orange-500/10 text-orange-400 border-orange-500/20',
}

const EMPTY_FORM = { code: '', name: '', type: 'ASSET', cash_flow_category: '', description: '' }

export default function AccountsPage() {
  const [accounts, setAccounts] = useState<Account[]>([])
  const [loading, setLoading] = useState(true)
  const [showDialog, setShowDialog] = useState(false)
  const [editTarget, setEditTarget] = useState<Account | null>(null)
  const [form, setForm] = useState(EMPTY_FORM)
  const [saving, setSaving] = useState(false)

  async function load() {
    try {
      const data = await clientFetchJSON<Account[]>('/accounts')
      setAccounts(data)
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : 'Failed to load accounts')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [])

  function openCreate() {
    setEditTarget(null)
    setForm(EMPTY_FORM)
    setShowDialog(true)
  }

  function openEdit(account: Account) {
    setEditTarget(account)
    setForm({
      code: account.code,
      name: account.name,
      type: account.type,
      cash_flow_category: account.cash_flow_category ?? '',
      description: account.description ?? '',
    })
    setShowDialog(true)
  }

  async function handleSave() {
    setSaving(true)
    try {
      const body = {
        code: form.code,
        name: form.name,
        type: form.type,
        cash_flow_category: form.cash_flow_category || null,
        description: form.description || null,
      }
      if (editTarget) {
        await clientFetch(`/accounts/${editTarget.id}`, {
          method: 'PUT',
          body: JSON.stringify({ name: body.name, cash_flow_category: body.cash_flow_category, description: body.description }),
        })
        toast.success('Account updated')
      } else {
        await clientFetch('/accounts', { method: 'POST', body: JSON.stringify(body) })
        toast.success('Account created')
      }
      setShowDialog(false)
      load()
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : 'Save failed')
    } finally {
      setSaving(false)
    }
  }

  async function handleDelete(account: Account) {
    if (!confirm(`Delete account "${account.name}"?`)) return
    try {
      await clientFetch(`/accounts/${account.id}`, { method: 'DELETE' })
      toast.success('Account deleted')
      load()
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : 'Delete failed')
    }
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-semibold">Chart of Accounts</h1>
        <Button onClick={openCreate} size="sm">
          <Plus className="h-4 w-4 mr-1" /> New Account
        </Button>
      </div>

      <Card>
        <CardContent className="p-0">
          {loading ? (
            <p className="p-6 text-muted-foreground text-sm">Loading…</p>
          ) : accounts.length === 0 ? (
            <p className="p-6 text-muted-foreground text-sm">No accounts yet. Create one to get started.</p>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-left text-muted-foreground">
                  <th className="px-4 py-3 font-medium">Code</th>
                  <th className="px-4 py-3 font-medium">Name</th>
                  <th className="px-4 py-3 font-medium">Type</th>
                  <th className="px-4 py-3 font-medium">Cash Flow</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3 font-medium w-20"></th>
                </tr>
              </thead>
              <tbody>
                {accounts.map((account) => (
                  <tr key={account.id} className="border-b border-border/50 last:border-0 hover:bg-accent/30">
                    <td className="px-4 py-3 font-mono text-muted-foreground">{account.code}</td>
                    <td className="px-4 py-3 font-medium">{account.name}</td>
                    <td className="px-4 py-3">
                      <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs border ${TYPE_COLORS[account.type] ?? ''}`}>
                        {account.type}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-muted-foreground">{account.cash_flow_category ?? '—'}</td>
                    <td className="px-4 py-3">
                      <Badge variant={account.is_active ? 'default' : 'secondary'}>
                        {account.is_active ? 'Active' : 'Inactive'}
                      </Badge>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex gap-1">
                        <Button variant="ghost" size="icon" className="h-7 w-7" onClick={() => openEdit(account)}>
                          <Pencil className="h-3.5 w-3.5" />
                        </Button>
                        <Button variant="ghost" size="icon" className="h-7 w-7 text-destructive hover:text-destructive" onClick={() => handleDelete(account)}>
                          <Trash2 className="h-3.5 w-3.5" />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </CardContent>
      </Card>

      <Dialog open={showDialog} onOpenChange={setShowDialog}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{editTarget ? 'Edit Account' : 'New Account'}</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 pt-2">
            <div className="space-y-1">
              <Label>Code</Label>
              <Input value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} disabled={!!editTarget} placeholder="1000" />
            </div>
            <div className="space-y-1">
              <Label>Name</Label>
              <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Cash and Cash Equivalents" />
            </div>
            <div className="space-y-1">
              <Label>Type</Label>
              <Select value={form.type} onValueChange={(v) => setForm({ ...form, type: v ?? form.type })} disabled={!!editTarget}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  {ACCOUNT_TYPES.map((t) => <SelectItem key={t} value={t}>{t}</SelectItem>)}
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1">
              <Label>Cash Flow Category</Label>
              <Select value={form.cash_flow_category || '_none'} onValueChange={(v) => setForm({ ...form, cash_flow_category: !v || v === '_none' ? '' : v })}>
                <SelectTrigger><SelectValue placeholder="None" /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="_none">None</SelectItem>
                  {CASH_FLOW_CATS.map((c) => <SelectItem key={c} value={c}>{c}</SelectItem>)}
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1">
              <Label>Description</Label>
              <Input value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} placeholder="Optional" />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setShowDialog(false)}>Cancel</Button>
              <Button onClick={handleSave} disabled={saving}>{saving ? 'Saving…' : 'Save'}</Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  )
}
