import type { POStatus } from '../types'

const STYLES: Record<POStatus, string> = {
  DRAFT: 'bg-slate-100 text-slate-700 ring-slate-300',
  SUBMITTED: 'bg-amber-50 text-amber-700 ring-amber-300',
  APPROVED: 'bg-emerald-50 text-emerald-700 ring-emerald-300',
  REJECTED: 'bg-red-50 text-red-700 ring-red-300',
}

export function StatusBadge({ status }: { status: POStatus }) {
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${STYLES[status]}`}>
      {status}
    </span>
  )
}
