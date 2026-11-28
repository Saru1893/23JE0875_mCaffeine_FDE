import { createContext, useContext, useEffect, useState, ReactNode } from 'react'
import { api } from '../services/api'
import type { User } from '../types'

interface AuthCtx {
  user: User | null
  loading: boolean
  login: (username: string, password: string) => Promise<void>
  logout: () => void
  isApprover: boolean
  isCreator: boolean
}

const Ctx = createContext<AuthCtx>({
  user: null, loading: true, login: async () => {}, logout: () => {},
  isApprover: false, isCreator: false,
})

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const token = localStorage.getItem('pep_token')
    if (!token) { setLoading(false); return }
    api.get<User>('/auth/me')
      .then((r) => setUser(r.data))
      .catch(() => { localStorage.removeItem('pep_token'); localStorage.removeItem('pep_user') })
      .finally(() => setLoading(false))
  }, [])

  const login = async (username: string, password: string) => {
    const r = await api.post('/auth/login', { username, password })
    localStorage.setItem('pep_token', r.data.access_token)
    localStorage.setItem('pep_user', JSON.stringify(r.data.user))
    setUser(r.data.user)
  }

  const logout = () => {
    localStorage.removeItem('pep_token')
    localStorage.removeItem('pep_user')
    setUser(null)
  }

  return (
    <Ctx.Provider value={{
      user, loading, login, logout,
      isApprover: !!user?.roles.includes('APPROVER'),
      isCreator: !!user?.roles.includes('CREATOR'),
    }}>
      {children}
    </Ctx.Provider>
  )
}

export const useAuth = () => useContext(Ctx)
