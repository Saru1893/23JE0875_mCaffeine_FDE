import { Link, NavLink, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { Button } from './ui'

export function Layout({ children }: { children: React.ReactNode }) {
  const { user, logout, isApprover, isCreator } = useAuth()
  const nav = useNavigate()

  const linkCls = ({ isActive }: { isActive: boolean }) =>
    `rounded-lg px-3 py-2 text-sm font-medium ${isActive ? 'bg-brand-50 text-brand-700' : 'text-slate-600 hover:bg-slate-100'}`

  return (
    <div className="min-h-screen">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3">
          <Link to="/" className="text-lg font-semibold text-brand-700">PEP PO Management</Link>
          <nav className="flex items-center gap-1">
            <NavLink to="/" end className={linkCls}>Dashboard</NavLink>
            {isCreator && <NavLink to="/upload" className={linkCls}>Upload PO</NavLink>}
            {isApprover && <NavLink to="/approvals" className={linkCls}>Approvals</NavLink>}
          </nav>
          <div className="flex items-center gap-3">
            <span className="text-sm text-slate-600">
              {user?.username}
              <span className="ml-2 rounded bg-slate-100 px-1.5 py-0.5 text-xs text-slate-500">
                {user?.roles.join(' + ')}
              </span>
            </span>
            <Button variant="ghost" onClick={() => { logout(); nav('/login') }}>Logout</Button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-6">{children}</main>
    </div>
  )
}
