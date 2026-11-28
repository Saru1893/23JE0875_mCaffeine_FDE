import { Link, NavLink, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { Button } from './ui'

export function Layout({ children }: { children: React.ReactNode }) {
  const { user, logout, isApprover, isCreator } = useAuth()
  const nav = useNavigate()

  const linkCls = ({ isActive }: { isActive: boolean }) =>
    `rounded-lg px-3.5 py-2 text-sm font-medium transition ${isActive ? 'bg-brand-50 text-brand-700 shadow-sm' : 'text-slate-500 hover:bg-slate-100 hover:text-slate-800'}`

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-10 border-b border-slate-200/70 bg-white/80 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3">
          <Link to="/" className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-brand-600 to-brand-400 text-sm font-bold text-white shadow-sm">P</span>
            <span className="text-base font-bold tracking-tight text-slate-900">PEP <span className="text-brand-600">PO</span> Management</span>
          </Link>
          <nav className="flex items-center gap-1 rounded-xl bg-slate-100/70 p-1">
            <NavLink to="/" end className={linkCls}>Dashboard</NavLink>
            {isCreator && <NavLink to="/upload" className={linkCls}>Upload PO</NavLink>}
            {isApprover && <NavLink to="/approvals" className={linkCls}>Approvals</NavLink>}
          </nav>
          <div className="flex items-center gap-3">
            <div className="hidden text-right sm:block">
              <p className="text-sm font-medium leading-tight text-slate-800">{user?.username}</p>
              <p className="text-xs leading-tight text-slate-400">{user?.roles.join(' + ')}</p>
            </div>
            <span className="flex h-8 w-8 items-center justify-center rounded-full bg-brand-100 text-xs font-bold text-brand-700">
              {user?.username.slice(0, 2).toUpperCase()}
            </span>
            <Button variant="ghost" onClick={() => { logout(); nav('/login') }}>Logout</Button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-6">{children}</main>
    </div>
  )
}
