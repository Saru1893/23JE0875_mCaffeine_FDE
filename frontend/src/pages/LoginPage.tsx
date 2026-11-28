import { FormEvent, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { apiError } from '../services/api'
import { Button, Card, Input } from '../components/ui'

export function LoginPage() {
  const { login } = useAuth()
  const nav = useNavigate()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      await login(username, password)
      nav('/')
    } catch (err) {
      setError(apiError(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex min-h-screen">
      {/* Brand panel */}
      <div className="hidden w-1/2 flex-col justify-between bg-gradient-to-br from-brand-800 via-brand-700 to-brand-500 p-12 text-white lg:flex">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-white/15 text-lg font-bold backdrop-blur">
            P
          </div>
          <span className="text-lg font-semibold tracking-tight">PEP Brands</span>
        </div>
        <div>
          <h2 className="text-3xl font-bold leading-tight">Purchase Order<br />Management</h2>
          <p className="mt-4 max-w-sm text-sm text-brand-100">
            Upload PO PDFs, review auto-extracted data, and manage approvals — all in one place.
          </p>
        </div>
        <p className="text-xs text-brand-200">FDE Technical Assignment · 23JE0875</p>
      </div>

      {/* Form panel */}
      <div className="flex flex-1 items-center justify-center bg-slate-50 px-4">
        <div className="w-full max-w-sm">
          <div className="mb-8 lg:hidden">
            <h1 className="text-2xl font-bold text-brand-700">PEP PO Management</h1>
          </div>
          <Card className="p-8 shadow-lift">
            <h2 className="text-xl font-bold text-slate-900">Welcome back</h2>
            <p className="mb-6 mt-1 text-sm text-slate-500">Sign in to manage purchase orders</p>
            <form onSubmit={submit} className="space-y-4">
              <Input label="Username or email" value={username} onChange={(e) => setUsername(e.target.value)} required autoFocus />
              <Input label="Password" type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />
              {error && <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 ring-1 ring-inset ring-red-200">{error}</p>}
              <Button type="submit" disabled={busy} className="w-full">
                {busy ? 'Signing in…' : 'Sign in'}
              </Button>
            </form>
          </Card>
          <p className="mt-6 text-center text-xs text-slate-400">
            Demo accounts: creator1 · approver1 · lead1 — password <code className="rounded bg-slate-200 px-1">ChangeMe123!</code>
          </p>
        </div>
      </div>
    </div>
  )
}
