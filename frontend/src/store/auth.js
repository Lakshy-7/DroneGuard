import { create } from 'zustand'

const KEY = 'droneguard.session'
const read = () => {
  try { return JSON.parse(sessionStorage.getItem(KEY)) || {} } catch { return {} }
}

export const useAuth = create((set, get) => ({
  accessToken: null,
  refreshToken: null,
  user: null,
  ...read(),
  setSession(data) {
    const next = { accessToken: data.access_token, refreshToken: data.refresh_token, user: data.user }
    try { sessionStorage.setItem(KEY, JSON.stringify(next)) } catch { /* storage blocked */ }
    set(next)
  },
  setUser(user) {
    set({ user })
    const { accessToken, refreshToken } = get()
    try { sessionStorage.setItem(KEY, JSON.stringify({ accessToken, refreshToken, user })) } catch { /* ignore */ }
  },
  clear() {
    try { sessionStorage.removeItem(KEY) } catch { /* ignore */ }
    set({ accessToken: null, refreshToken: null, user: null })
  },
}))

export const useRole = () => {
  const role = useAuth((s) => s.user?.role)
  return { isAdmin: role === 'ADMIN', isStaff: role === 'ADMIN' || role === 'OPERATOR' }
}
