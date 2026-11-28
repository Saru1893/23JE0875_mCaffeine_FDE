import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../services/api'
import { useAuth } from '../context/AuthContext'
import type { PurchaseOrder } from '../types'
import { StatusBadge } from '../components/StatusBadge'
import { Card, EmptyState, Spinner } from '../components/ui'
import { fmtDate, fmtMoney } from '../utils/format'

export function DashboardPage() {
  const { user, isCreator, isApprover } = useAuth()
  const [pos, setPos] = useState<PurchaseOrder[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api.get<PurchaseOrder[]>('/purchase-orders')
      .then((r) => setPos(r.data))
      .finally(() => setLoading(false))
  }, [])

  const mine = pos.filter((p) => p.creator_id === user?.id)
  const count = (s: string) => mine.filter((p) => p.status === s).length
  const pendingApprovals = pos.filter((p) => p.status === 'SUBMITTED' && p.creator_id !== user?.id)

  return (
    <div className="space-y-6">
      {isCreator && (
        <>
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-5">
            {[
              ['Total POs', mine.length, 'text-brand-600 bg-brand-50'],
              ['Draft', count('DRAFT'), 'text-slate-600 bg-slate-100'],
              ['Submitted', count('SUBMITTED'), 'text-amber-600 bg-amber-50'],
              ['Approved', count('APPROVED'), 'text-emerald-600 bg-emerald-50'],
              ['Rejected', count('REJECTED'), 'text-red-600 bg-red-50'],
            ].map(([label, n, accent]) => (
              <Card key={label as string} className="overflow-hidden p-0">
                <div className={`px-4 py-1.5 text-[11px] font-semibold uppercase tracking-wide ${accent}`}>{label}</div>
                <div className="px-4 py-3">
                  <p className="text-2xl font-bold text-slate-900">{n}</p>
                </div>
              </Card>
            ))}
          </div>
          <div className="flex justify-end">
            <Link to="/upload" className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700">
              Upload PO
            </Link>
          </div>
        </>
      )}

      {isApprover && pendingApprovals.length > 0 && (
        <Card className="p-4">
          <h2 className="mb-3 text-sm font-semibold text-amber-700">
            {pendingApprovals.length} PO{pendingApprovals.length > 1 ? 's' : ''} pending your approval
          </h2>
          <ul className="divide-y divide-slate-100">
            {pendingApprovals.slice(0, 5).map((p) => (
              <li key={p.id} className="flex items-center justify-between py-2 text-sm">
                <span>
                  <span className="font-medium">{p.po_number}</span>
                  <span className="ml-2 text-slate-500">{p.vendor_name}</span>
                  <span className="ml-2 text-slate-400">by {p.creator_username}</span>
                </span>
                <span className="flex items-center gap-3">
                  <span className="font-medium">{fmtMoney(p.document_total)}</span>
                  <Link to={`/pos/${p.id}`} className="text-brand-600 hover:underline">Review</Link>
                </span>
              </li>
            ))}
          </ul>
          <Link to="/approvals" className="mt-2 inline-block text-sm text-brand-600 hover:underline">
            View all approvals →
          </Link>
        </Card>
      )}

      <Card>
        <div className="border-b border-slate-200 px-4 py-3">
          <h2 className="text-sm font-semibold text-slate-800">{isCreator ? 'My Purchase Orders' : 'All Purchase Orders'}</h2>
        </div>
        {loading ? <Spinner /> : pos.length === 0 ? (
          <div className="p-4"><EmptyState title="No purchase orders yet" hint={isCreator ? 'Upload a PO PDF to get started' : undefined} /></div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-left text-xs uppercase text-slate-500">
                  <th className="px-4 py-2">PO Number</th>
                  <th className="px-4 py-2">Vendor</th>
                  <th className="px-4 py-2">Date</th>
                  <th className="px-4 py-2 text-right">Total</th>
                  {isApprover && <th className="px-4 py-2">Creator</th>}
                  <th className="px-4 py-2">Status</th>
                  <th className="px-4 py-2"></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {pos.map((p) => (
                  <tr key={p.id} className="hover:bg-slate-50">
                    <td className="px-4 py-2 font-medium">{p.po_number}</td>
                    <td className="px-4 py-2">{p.vendor_name}</td>
                    <td className="px-4 py-2">{fmtDate(p.po_date)}</td>
                    <td className="px-4 py-2 text-right">{fmtMoney(p.document_total)}</td>
                    {isApprover && <td className="px-4 py-2 text-slate-500">{p.creator_username}</td>}
                    <td className="px-4 py-2"><StatusBadge status={p.status} /></td>
                    <td className="px-4 py-2 text-right">
                      <Link to={`/pos/${p.id}`} className="text-brand-600 hover:underline">View</Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  )
}
