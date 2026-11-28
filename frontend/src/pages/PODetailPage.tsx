import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, apiError } from '../services/api'
import { useAuth } from '../context/AuthContext'
import type { HistoryEntry, PurchaseOrder } from '../types'
import { StatusBadge } from '../components/StatusBadge'
import { Button, Card, Spinner, Textarea } from '../components/ui'
import { fmtDate, fmtDateTime, fmtMoney } from '../utils/format'

export function PODetailPage() {
  const { id } = useParams()
  const nav = useNavigate()
  const { user, isApprover } = useAuth()
  const [po, setPo] = useState<PurchaseOrder | null>(null)
  const [history, setHistory] = useState<HistoryEntry[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [actionBusy, setActionBusy] = useState(false)
  const [rejectOpen, setRejectOpen] = useState(false)
  const [reason, setReason] = useState('')

  const load = () => {
    Promise.all([
      api.get<PurchaseOrder>(`/purchase-orders/${id}`),
      api.get<HistoryEntry[]>(`/purchase-orders/${id}/history`),
    ]).then(([p, h]) => {
      setPo(p.data)
      setHistory(h.data)
    }).catch((e) => setError(apiError(e)))
      .finally(() => setLoading(false))
  }

  useEffect(load, [id])

  const isOwner = po?.creator_id === user?.id
  const canEdit = isOwner && (po?.status === 'DRAFT' || po?.status === 'REJECTED')
  const canSubmit = isOwner && (po?.status === 'DRAFT' || po?.status === 'REJECTED')
  const canDecide = isApprover && po?.status === 'SUBMITTED' && !isOwner

  const act = async (action: 'submit' | 'approve' | 'reject', body?: object) => {
    setActionBusy(true)
    setError('')
    try {
      await api.post(`/purchase-orders/${id}/${action}`, body ?? {})
      setRejectOpen(false)
      setReason('')
      load()
    } catch (e) {
      setError(apiError(e))
    } finally {
      setActionBusy(false)
    }
  }

  const openPdf = async () => {
    try {
      const r = await api.get(`/purchase-orders/${id}/pdf`, { responseType: 'blob' })
      const url = URL.createObjectURL(r.data)
      window.open(url, '_blank')
    } catch (e) {
      setError(apiError(e))
    }
  }

  if (loading) return <Spinner />
  if (!po) return <p className="text-sm text-red-600">{error || 'Purchase order not found'}</p>

  const errors = po.validation.filter((v) => v.severity === 'error')
  const warnings = po.validation.filter((v) => v.severity === 'warning')

  return (
    <div className="space-y-4">
      <Card className="relative overflow-hidden p-5">
        <div className="absolute inset-y-0 left-0 w-1.5 bg-gradient-to-b from-brand-500 to-brand-300" />
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <h1 className="text-xl font-bold tracking-tight text-slate-900">{po.po_number}</h1>
            <StatusBadge status={po.status} />
            <span className="text-sm text-slate-500">{po.vendor_name}</span>
          </div>
          <div className="flex gap-2">
          {canEdit && <Link to={`/pos/${po.id}/edit`}><Button variant="secondary">Edit</Button></Link>}
          {canSubmit && <Button onClick={() => act('submit')} disabled={actionBusy}>Submit for approval</Button>}
          {canDecide && !rejectOpen && (
            <>
              <Button onClick={() => act('approve')} disabled={actionBusy}>Approve</Button>
              <Button variant="danger" onClick={() => setRejectOpen(true)} disabled={actionBusy}>Reject</Button>
            </>
          )}
          </div>
        </div>
      </Card>

      {error && <p className="rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 ring-1 ring-inset ring-red-200">{error}</p>}

      {rejectOpen && (
        <Card className="border-red-200 p-4">
          <h3 className="mb-2 text-sm font-semibold text-red-700">Reject this PO</h3>
          <Textarea label="Reason (required)" value={reason} onChange={(e) => setReason(e.target.value)} rows={2} />
          <div className="mt-3 flex gap-2">
            <Button variant="danger" disabled={actionBusy || !reason.trim()} onClick={() => act('reject', { reason })}>
              Confirm rejection
            </Button>
            <Button variant="secondary" onClick={() => setRejectOpen(false)}>Cancel</Button>
          </div>
        </Card>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        <Card className="p-4">
          <h2 className="mb-3 text-sm font-semibold text-slate-700">PO Details</h2>
          <dl className="space-y-2 text-sm">
            <div className="flex justify-between"><dt className="text-slate-500">PO Number</dt><dd className="font-medium">{po.po_number}</dd></div>
            <div className="flex justify-between"><dt className="text-slate-500">PO Date</dt><dd>{fmtDate(po.po_date)}</dd></div>
            <div className="flex justify-between"><dt className="text-slate-500">Vendor</dt><dd className="text-right font-medium">{po.vendor_name}</dd></div>
            {po.vendor_address && <div className="text-xs text-slate-500">{po.vendor_address}</div>}
            <div className="flex justify-between"><dt className="text-slate-500">Creator</dt><dd>{po.creator_username}</dd></div>
            <div className="flex justify-between"><dt className="text-slate-500">Extraction</dt><dd>{po.extraction_method ?? 'manual'}</dd></div>
            <div className="flex justify-between"><dt className="text-slate-500">Created</dt><dd>{fmtDateTime(po.created_at)}</dd></div>
          </dl>
          {po.pdf_storage_path && (
            <button onClick={openPdf} className="mt-3 inline-block text-sm text-brand-600 hover:underline">
              View original PDF
            </button>
          )}
        </Card>

        <Card className="p-4">
          <h2 className="mb-3 text-sm font-semibold text-slate-700">Financial Validation</h2>
          <dl className="space-y-2 text-sm">
            <div className="flex justify-between"><dt className="text-slate-500">PO Total (document)</dt><dd className="font-medium">{fmtMoney(po.document_total)}</dd></div>
            <div className="flex justify-between"><dt className="text-slate-500">Calculated total (lines)</dt><dd>{fmtMoney(po.calculated_total)}</dd></div>
            <div className="flex justify-between">
              <dt className="text-slate-500">Totals match</dt>
              <dd className={po.totals_match ? 'text-emerald-600' : 'text-red-600'}>
                {po.totals_match === null ? '—' : po.totals_match ? 'Yes' : 'No'}
              </dd>
            </div>
          </dl>
          {errors.length > 0 && (
            <ul className="mt-3 space-y-1">
              {errors.map((v, i) => <li key={i} className="text-xs text-red-600">• {v.message}</li>)}
            </ul>
          )}
          {warnings.map((v, i) => <p key={i} className="mt-2 text-xs text-amber-600">• {v.message}</p>)}
          {po.validation.length === 0 && <p className="mt-2 text-xs text-emerald-600">All checks passed</p>}
        </Card>
      </div>

      <Card>
        <div className="border-b border-slate-200 px-4 py-3"><h2 className="text-sm font-semibold text-slate-700">Line Items</h2></div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-left text-xs uppercase text-slate-500">
                <th className="px-4 py-2">SKU</th><th className="px-4 py-2">Description</th>
                <th className="px-4 py-2 text-right">Qty</th><th className="px-4 py-2 text-right">Unit Price</th>
                <th className="px-4 py-2 text-right">Line Total</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {po.line_items.map((li) => (
                <tr key={li.id}>
                  <td className="px-4 py-2 font-medium">{li.sku}</td>
                  <td className="px-4 py-2">{li.description}</td>
                  <td className="px-4 py-2 text-right">{li.quantity}</td>
                  <td className="px-4 py-2 text-right">{fmtMoney(li.unit_price)}</td>
                  <td className="px-4 py-2 text-right">{fmtMoney(li.line_total)}</td>
                </tr>
              ))}
              {po.line_items.length === 0 && (
                <tr><td colSpan={5} className="px-4 py-6 text-center text-sm text-slate-400">No line items</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>

      <Card>
        <div className="border-b border-slate-200 px-4 py-3"><h2 className="text-sm font-semibold text-slate-700">Action History</h2></div>
        <ul className="divide-y divide-slate-100 px-4">
          {history.map((h) => (
            <li key={h.id} className="flex items-center justify-between py-2 text-sm">
              <span>
                <span className="font-medium">{h.action}</span>
                {h.previous_status && <span className="text-slate-500"> {h.previous_status} → {h.new_status}</span>}
                {h.remark && <span className="ml-2 text-slate-500">— {h.remark}</span>}
              </span>
              <span className="text-xs text-slate-400">{h.username} · {fmtDateTime(h.created_at)}</span>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  )
}
