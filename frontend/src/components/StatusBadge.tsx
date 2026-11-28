import type { POStatus } from '../types'

const STYLES: Record<POStatus, { badge: string; dot: string }> = {
  DRAFT: { badge: 'bg-slate-100 text-slate-600 ring-slate-300', dot: 'bg-slate-400' },
  SUBMITTED: { badge: 'bg-amber-50 text-amber-700 ring-amber-300', dot: 'bg-amber-500' },
  APPROVED: { badge: 'bg-emerald-50 text-emerald-700 ring-emerald-300', dot: 'bg-emerald-500' },
  REJECTED: { badge: 'bg-red-50 text-red-700 ring-red-300', dot: 'bg-red-500' },
}

export function StatusBadge({ status }: { status: POStatus }) {
  const s = STYLES[status]
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${s.badge}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${s.dot}`} />
      {status}
    </span>
  )
}
