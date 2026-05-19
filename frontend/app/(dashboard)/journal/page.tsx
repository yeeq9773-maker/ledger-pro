'use client'

import { useEffect, useState } from 'react'
import { toast } from 'sonner'
import { clientFetchJSON, clientFetch, ApiError } from '@/lib/api'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Card, CardContent } from '@/components/ui/card'
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Plus, Trash2, ChevronDown, ChevronRight } from 'lucide-react'

interface JournalLine {
  id: string
  account_id: string
  debit: number
  credit: number
}

interface JournalEntry {
  id: string
  date: string
  description: string
  reference: string | null
  created_by: string
  lines: JournalLine[]
}

interface Account {
  id: string
  code: string
  name: string
  type: string
}

interface LineForm {
  account_id: string
  debit: string
  credit: string
}

const EMPTY_LINE: LineForm = { account_id: '', debit: '', credit: '' }

function fmt(n: number) {
  return n === 0 ? '—' : new Intl.NumberFormat('en-US', { minimumFractionDigits: 2 }).format(n)
}

export default function JournalPage() {
  const [entries, setEntries] = useState<JournalEntry[]>([])
  const [accounts, setAccounts] = useState<Account[]>([])
  const [loading, setLoading] = useState(true)
  const [expanded, setExpanded] = useState<Set<string>>(new Set())
  const [showDialog, setShowDialog] = useState(false)
  const [form, setForm] = useState({ date: '', description: '', reference: '' })
  const [lines, setLines] = useState<LineForm[]>([{ ...EMPTY_LINE }, { ...EMPTY_LINE }])
  const [saving, setSaving] = useState(false)

  async function load() {
    try {
      const [e, a] = await Promise.all([
        clientFetchJSON<JournalEntry[]>('/journal-entries?limit=100'),
        clientFetchJSON<Account[]>('/accounts'),
      ])
      setEntries(e)
      setAccounts(a)
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : 'Failed to load')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [])

  function toggle(id: string) {
    setExpanded((prev) => {
      const next = new Set(prev)
      if (next.has(id)) { next.delete(id) } else { next.add(id) }
      return next
    })
  }

  function openCreate() {
    const today = new Date().toISOString().split('T')[0]
    setForm({ date: today, description: '', reference: '' })
    setLines([{ ...EMPTY_LINE }, { ...EMPTY_LINE }])
    setShowDialog(true)
  }

  function updateLine(i: number, field: keyof LineForm, value: string) {
    setLines((prev) => prev.map((l, idx) => idx === i ? { ...l, [field]: value } : l))
  }

  function addLine() {
    setLines((prev) => [...prev, { ...EMPTY_LINE }])
  }

  function removeLine(i: number) {
    if (lines.length <= 2) return
    setLines((prev) => prev.filter((_, idx) => idx !== i))
  }

  async function handleSave() {
    const totalDebit = lines.reduce((s, l) => s + (parseFloat(l.debit) || 0), 0)
    const totalCredit = lines.reduce((s, l) => s + (parseFloat(l.credit) || 0), 0)
    if (Math.abs(totalDebit - totalCredit) > 0.001) {
      toast.error(`Debits ($${totalDebit.toFixed(2)}) must equal credits ($${totalCredit.toFixed(2)})`)
      return
    }
    setSaving(true)
    try {
      await clientFetch('/journal-entries', {
        method: 'POST',
        body: JSON.stringify({
          date: form.date,
          description: form.description,
          reference: form.reference || null,
          lines: lines.map((l) => ({
            account_id: l.account_id,
            debit: parseFloat(l.debit) || 0,
            credit: parseFloat(l.credit) || 0,
          })),
        }),
      })
      toast.success('Journal entry created')
      setShowDialog(false)
      load()
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : 'Save failed')
    } finally {
      setSaving(false)
    }
  }

  async function handleDelete(entry: JournalEntry) {
    if (!confirm(`Delete entry "${entry.description}"?`)) return
    try {
      await clientFetch(`/journal-entries/${entry.id}`, { method: 'DELETE' })
      toast.success('Entry deleted')
      load()
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : 'Delete failed')
    }
  }

  const accountMap = Object.fromEntries(accounts.map((a) => [a.id, a]))

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-semibold">Journal Entries</h1>
        <Button onClick={openCreate} size="sm">
          <Plus className="h-4 w-4 mr-1" /> New Entry
        </Button>
      </div>

      <Card>
        <CardContent className="p-0">
          {loading ? (
            <p className="p-6 text-muted-foreground text-sm">Loading…</p>
          ) : entries.length === 0 ? (
            <p className="p-6 text-muted-foreground text-sm">No journal entries yet.</p>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-left text-muted-foreground">
                  <th className="px-4 py-3 font-medium w-8"></th>
                  <th className="px-4 py-3 font-medium">Date</th>
                  <th className="px-4 py-3 font-medium">Description</th>
                  <th className="px-4 py-3 font-medium">Reference</th>
                  <th className="px-4 py-3 font-medium w-16"></th>
                </tr>
              </thead>
              <tbody>
                {entries.map((entry) => (
                  <>
                    <tr
                      key={entry.id}
                      className="border-b border-border/50 hover:bg-accent/30 cursor-pointer"
                      onClick={() => toggle(entry.id)}
                    >
                      <td className="px-4 py-3 text-muted-foreground">
                        {expanded.has(entry.id) ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
                      </td>
                      <td className="px-4 py-3 text-muted-foreground">{entry.date}</td>
                      <td className="px-4 py-3 font-medium">{entry.description}</td>
                      <td className="px-4 py-3 text-muted-foreground">{entry.reference ?? '—'}</td>
                      <td className="px-4 py-3" onClick={(e) => e.stopPropagation()}>
                        <Button variant="ghost" size="icon" className="h-7 w-7 text-destructive hover:text-destructive" onClick={() => handleDelete(entry)}>
                          <Trash2 className="h-3.5 w-3.5" />
                        </Button>
                      </td>
                    </tr>
                    {expanded.has(entry.id) && (
                      <tr key={`${entry.id}-lines`} className="border-b border-border/50 bg-muted/30">
                        <td></td>
                        <td colSpan={4} className="px-4 py-3">
                          <table className="w-full text-xs">
                            <thead>
                              <tr className="text-muted-foreground">
                                <th className="text-left pb-1 font-medium">Account</th>
                                <th className="text-right pb-1 font-medium pr-8">Debit</th>
                                <th className="text-right pb-1 font-medium">Credit</th>
                              </tr>
                            </thead>
                            <tbody>
                              {entry.lines.map((line) => {
                                const acc = accountMap[line.account_id]
                                return (
                                  <tr key={line.id}>
                                    <td className="py-0.5">{acc ? `${acc.code} — ${acc.name}` : line.account_id}</td>
                                    <td className="text-right pr-8 py-0.5 tabular-nums">{fmt(line.debit)}</td>
                                    <td className="text-right py-0.5 tabular-nums">{fmt(line.credit)}</td>
                                  </tr>
                                )
                              })}
                            </tbody>
                          </table>
                        </td>
                      </tr>
                    )}
                  </>
                ))}
              </tbody>
            </table>
          )}
        </CardContent>
      </Card>

      <Dialog open={showDialog} onOpenChange={setShowDialog}>
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle>New Journal Entry</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 pt-2">
            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-1">
                <Label>Date</Label>
                <Input type="date" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} />
              </div>
              <div className="space-y-1">
                <Label>Reference</Label>
                <Input value={form.reference} onChange={(e) => setForm({ ...form, reference: e.target.value })} placeholder="Optional" />
              </div>
            </div>
            <div className="space-y-1">
              <Label>Description</Label>
              <Input value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} placeholder="Transaction description" />
            </div>

            <div>
              <div className="flex items-center justify-between mb-2">
                <Label>Lines</Label>
                <Button variant="outline" size="sm" onClick={addLine}><Plus className="h-3.5 w-3.5 mr-1" /> Add Line</Button>
              </div>
              <div className="space-y-2">
                <div className="grid grid-cols-[1fr_120px_120px_32px] gap-2 text-xs text-muted-foreground px-1">
                  <span>Account</span><span>Debit</span><span>Credit</span><span></span>
                </div>
                {lines.map((line, i) => (
                  <div key={i} className="grid grid-cols-[1fr_120px_120px_32px] gap-2">
                    <Select value={line.account_id || '_none'} onValueChange={(v) => updateLine(i, 'account_id', !v || v === '_none' ? '' : v)}>
                      <SelectTrigger className="h-8 text-sm"><SelectValue placeholder="Select account" /></SelectTrigger>
                      <SelectContent>
                        {accounts.map((a) => <SelectItem key={a.id} value={a.id}>{a.code} — {a.name}</SelectItem>)}
                      </SelectContent>
                    </Select>
                    <Input className="h-8 text-sm" placeholder="0.00" value={line.debit} onChange={(e) => updateLine(i, 'debit', e.target.value)} />
                    <Input className="h-8 text-sm" placeholder="0.00" value={line.credit} onChange={(e) => updateLine(i, 'credit', e.target.value)} />
                    <Button variant="ghost" size="icon" className="h-8 w-8 text-muted-foreground" onClick={() => removeLine(i)} disabled={lines.length <= 2}>
                      <Trash2 className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                ))}
              </div>
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setShowDialog(false)}>Cancel</Button>
              <Button onClick={handleSave} disabled={saving}>{saving ? 'Saving…' : 'Post Entry'}</Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  )
}
