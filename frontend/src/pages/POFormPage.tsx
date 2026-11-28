import { FormEvent, useEffect, useState } from 'react'
import { useLocation, useNavigate, useParams } from 'react-router-dom'
import { api, apiError } from '../services/api'
import type { ExtractedPO, LineItem, PurchaseOrder, ValidationIssue } from '../types'
import { Button, Card, Input, Spinner, Textarea } from '../components/ui'
import { fmtMoney } from '../utils/format'

interface FormState {
  po_number: string
  po_date: string
  vendor_name: string
  vendor_address: string
  document_total: string
  line_items: LineItem[]
}

const emptyItem = (): LineItem => ({ sku: '', description: '', quantity: '', unit_price: '', line_total: '' })

function isoToInputDate(iso: string | null | undefined): string {
  if (!iso) return ''
  // backend sends YYYY-MM-DD
  return iso.slice(0, 10)
}

export function POFormPage() {
  const { id } = useParams()
  const isEdit = !!id
  const nav = useNavigate()
  const location = useLocation()
  const state = location.state as {
    pdf_storage_path?: string
    extraction_method?: string
    extracted?: ExtractedPO
    unreadableMessage?: string | null
  } | null

  const [form, setForm] = useState<FormState>({
    po_number: '', po_date: '', vendor_name: '', vendor_address: '',
    document_total: '', line_items: [emptyItem()],
  })
  const [pdfPath, setPdfPath] = useState<string | null>(state?.pdf_storage_path ?? null)
  const [extractionMethod, setExtractionMethod] = useState<string | null>(state?.extraction_method ?? null)
  const [unreadableMsg, setUnreadableMsg] = useState<string | null>(state?.unreadableMessage ?? null)
  const [issues, setIssues] = useState<ValidationIssue[]>([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(isEdit)
  const [saving, setSaving] = useState(false)
  const [poStatus, setPoStatus] = useState<string>('DRAFT')

  useEffect(() => {
    if (state?.extracted) {
      const ex = state.extracted
      setForm({
        po_number: ex.po_number ?? '',
        po_date: ex.po_date ?? '',
        vendor_name: ex.vendor_name ?? '',
        vendor_address: ex.vendor_address ?? '',
        document_total: ex.document_total ?? '',
        line_items: ex.line_items.length
          ? ex.line_items.map((li) => ({ ...li }))
          : [emptyItem()],
      })
    }
  }, [])

  useEffect(() => {
    if (!isEdit) return
    api.get<PurchaseOrder>(`/purchase-orders/${id}`)
      .then((r) => {
        const p = r.data
        setPoStatus(p.status)
        setPdfPath(p.pdf_storage_path)
        setExtractionMethod(p.extraction_method)
        setForm({
          po_number: p.po_number,
          po_date: isoToInputDate(p.po_date),
          vendor_name: p.vendor_name,
          vendor_address: p.vendor_address ?? '',
          document_total: String(p.document_total),
          line_items: p.line_items.length
            ? p.line_items.map((li) => ({
                sku: li.sku, description: li.description,
                quantity: String(li.quantity), unit_price: String(li.unit_price),
                line_total: String(li.line_total),
              }))
            : [emptyItem()],
        })
      })
      .catch((e) => setError(apiError(e)))
      .finally(() => setLoading(false))
  }, [id, isEdit])

  const editable = !isEdit || poStatus === 'DRAFT' || poStatus === 'REJECTED'

  const setField = (k: keyof FormState, v: string) => setForm((f) => ({ ...f, [k]: v }))
  const setItem = (idx: number, k: keyof LineItem, v: string) =>
    setForm((f) => ({
      ...f,
      line_items: f.line_items.map((li, i) => (i === idx ? { ...li, [k]: v } : li)),
    }))

  const issueFor = (field: string) => issues.find((i) => i.field === field || i.field.startsWith(field))

  const payload = () => ({
    po_number: form.po_number.trim(),
    po_date: form.po_date,
    vendor_name: form.vendor_name.trim(),
    vendor_address: form.vendor_address.trim() || null,
    document_total: form.document_total,
    line_items: form.line_items
      .filter((li) => li.sku.trim() || li.description.trim())
      .map((li) => ({
        sku: li.sku.trim(), description: li.description.trim(),
        quantity: li.quantity, unit_price: li.unit_price, line_total: li.line_total,
      })),
    ...(isEdit ? {} : {
      pdf_storage_path: pdfPath,
      extraction_method: extractionMethod ?? 'manual',
    }),
  })

  const save = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    setSaving(true)
    try {
      if (isEdit) {
        await api.put(`/purchase-orders/${id}`, payload())
        nav(`/pos/${id}`)
      } else {
        const r = await api.post('/purchase-orders', payload())
        nav(`/pos/${r.data.id}`)
      }
    } catch (err) {
      setError(apiError(err))
      setSaving(false)
    }
  }

  if (loading) return <Spinner />

  return (
    <div className="mx-auto max-w-4xl space-y-4">
      <h1 className="text-lg font-semibold">
        {isEdit ? `Edit PO ${form.po_number}` : 'Review & Save Purchase Order'}
      </h1>

      {unreadableMsg && (
        <div className="rounded-lg border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-800">
          {unreadableMsg}
        </div>
      )}
      {extractionMethod && (
        <p className="text-xs text-slate-500">
          Extraction method: <span className="font-medium">{extractionMethod}</span>
          {pdfPath && ' · Original PDF attached'}
        </p>
      )}
      {!editable && (
        <div className="rounded-lg border border-slate-300 bg-slate-50 px-4 py-3 text-sm text-slate-600">
          This PO is {poStatus} and cannot be edited.
        </div>
      )}

      <form onSubmit={save} className="space-y-4">
        <Card className="p-4">
          <h2 className="mb-3 text-sm font-semibold text-slate-700">Header</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <Input label="PO Number" value={form.po_number} disabled={!editable}
              onChange={(e) => setField('po_number', e.target.value)} error={issueFor('po_number')?.message} required />
            <Input label="PO Date" type="date" value={form.po_date} disabled={!editable}
              onChange={(e) => setField('po_date', e.target.value)} error={issueFor('po_date')?.message} required />
            <Input label="Vendor Name" value={form.vendor_name} disabled={!editable}
              onChange={(e) => setField('vendor_name', e.target.value)} error={issueFor('vendor_name')?.message} required />
            <Input label="PO Total (₹)" value={form.document_total} disabled={!editable}
              onChange={(e) => setField('document_total', e.target.value)} error={issueFor('document_total')?.message} required />
          </div>
          <div className="mt-4">
            <Textarea label="Vendor Address" value={form.vendor_address} disabled={!editable}
              onChange={(e) => setField('vendor_address', e.target.value)} rows={2} />
          </div>
        </Card>

        <Card className="p-4">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-700">Line Items</h2>
            {editable && (
              <Button variant="secondary" onClick={() => setForm((f) => ({ ...f, line_items: [...f.line_items, emptyItem()] }))}>
                + Add row
              </Button>
            )}
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-left text-xs uppercase text-slate-500">
                  <th className="py-2 pr-2">SKU</th>
                  <th className="py-2 pr-2">Description</th>
                  <th className="py-2 pr-2 text-right">Qty</th>
                  <th className="py-2 pr-2 text-right">Unit Price</th>
                  <th className="py-2 pr-2 text-right">Line Total</th>
                  {editable && <th className="py-2"></th>}
                </tr>
              </thead>
              <tbody>
                {form.line_items.map((li, idx) => {
                  const rowIssue = (suffix: string) =>
                    issues.find((i) => i.field === `line_items[${idx}].${suffix}`)?.message
                  return (
                    <tr key={idx} className="border-b border-slate-100">
                      <td className="py-1 pr-2"><input className="w-24 rounded border border-slate-300 px-2 py-1 text-sm" value={li.sku} disabled={!editable} onChange={(e) => setItem(idx, 'sku', e.target.value)} /></td>
                      <td className="py-1 pr-2"><input className="w-full min-w-48 rounded border border-slate-300 px-2 py-1 text-sm" value={li.description} disabled={!editable} onChange={(e) => setItem(idx, 'description', e.target.value)} /></td>
                      <td className="py-1 pr-2"><input className="w-20 rounded border border-slate-300 px-2 py-1 text-right text-sm" value={li.quantity} disabled={!editable} onChange={(e) => setItem(idx, 'quantity', e.target.value)} /></td>
                      <td className="py-1 pr-2"><input className="w-24 rounded border border-slate-300 px-2 py-1 text-right text-sm" value={li.unit_price} disabled={!editable} onChange={(e) => setItem(idx, 'unit_price', e.target.value)} /></td>
                      <td className="py-1 pr-2"><input className="w-24 rounded border border-slate-300 px-2 py-1 text-right text-sm" value={li.line_total} disabled={!editable} onChange={(e) => setItem(idx, 'line_total', e.target.value)} /></td>
                      {editable && (
                        <td className="py-1">
                          <button type="button" className="text-xs text-red-600 hover:underline"
                            onClick={() => setForm((f) => ({ ...f, line_items: f.line_items.filter((_, i) => i !== idx) }))}>
                            remove
                          </button>
                        </td>
                      )}
                      {(rowIssue('quantity') || rowIssue('unit_price') || rowIssue('line_total')) && (
                        <tr><td colSpan={6} className="pb-1 text-xs text-red-600">
                          {[rowIssue('quantity'), rowIssue('unit_price'), rowIssue('line_total')].filter(Boolean).join(' · ')}
                        </td></tr>
                      )}
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
          {issues.some((i) => i.field === 'line_items' && i.severity === 'warning') && (
            <p className="mt-2 text-xs text-amber-600">
              {issues.find((i) => i.field === 'line_items')?.message}
            </p>
          )}
        </Card>

        {error && <p className="rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}

        {editable && (
          <div className="flex gap-3">
            <Button type="submit" disabled={saving}>{saving ? 'Saving…' : isEdit ? 'Save changes' : 'Save as Draft'}</Button>
            <Button variant="secondary" onClick={() => nav(-1)}>Cancel</Button>
          </div>
        )}
      </form>
    </div>
  )
}
