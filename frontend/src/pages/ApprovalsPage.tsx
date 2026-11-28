import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../services/api'
import { useAuth } from '../context/AuthContext'
import type { PurchaseOrder } from '../types'
import { StatusBadge } from '../components/StatusBadge'
import { Card, EmptyState, Spinner } from '../components/ui'
import { fmtDate, fmtMoney } from '../utils/format'

export function ApprovalsPage() {
  const { user } = useAuth()
  const [pos, setPos] = useState<PurchaseOrder[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api.get<PurchaseOrder[]>('/purchase-orders', { params: { status: 'SUBMITTED' } })
      .then((r) => setPos(r.data.filter((p) => p.creator_id !== user?.id)))
      .finally(() => setLoading(false))
  }, [user])

  return (
    <Card>
      <div className="border-b border-slate-200 px-4 py-3">
        <h2 className="text-sm font-semibold text-slate-800">Pending Approvals</h2>
      </div>
      {loading ? <Spinner /> : pos.length === 0 ? (
        <div className="p-4"><EmptyState title="Nothing waiting for approval" /></div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-left text-xs uppercase text-slate-500">
                <th className="px-4 py-2">PO Number</th>
                <th className="px-4 py-2">Vendor</th>
                <th className="px-4 py-2 text-right">Amount</th>
                <th className="px-4 py-2">Creator</th>
                <th className="px-4 py-2">Submitted</th>
                <th className="px-4 py-2">Status</th>
                <th className="px-4 py-2"></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {pos.map((p) => (
                <tr key={p.id} className="hover:bg-slate-50">
                  <td className="px-4 py-2 font-medium">{p.po_number}</td>
                  <td className="px-4 py-2">{p.vendor_name}</td>
                  <td className="px-4 py-2 text-right">{fmtMoney(p.document_total)}</td>
                  <td className="px-4 py-2 text-slate-500">{p.creator_username}</td>
                  <td className="px-4 py-2">{fmtDate(p.updated_at)}</td>
                  <td className="px-4 py-2"><StatusBadge status={p.status} /></td>
                  <td className="px-4 py-2 text-right">
                    <Link to={`/pos/${p.id}`} className="text-brand-600 hover:underline">View details</Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  )
}
