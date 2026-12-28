import axios from 'axios'
import { useAuth } from '../store/auth'
import { toast } from '../store/toast'

const api = axios.create({ baseURL: '/api' })
let refreshing = null

api.interceptors.request.use((config) => {
  const token = useAuth.getState().accessToken
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

api.interceptors.response.use(undefined, async (error) => {
  const { config, response } = error
  const { refreshToken, setSession, clear } = useAuth.getState()
  if (response?.status === 401 && refreshToken && !config._retried && !config.url.startsWith('/auth/login')) {
    config._retried = true
    try {
      // One refresh at a time: the server revokes the session if a refresh token is reused.
      refreshing = refreshing || axios.post('/api/auth/refresh', { refresh_token: refreshToken })
        .then((r) => setSession(r.data)).finally(() => { refreshing = null })
      await refreshing
      return api(config)
    } catch {
      clear()
    }
  }
  return Promise.reject(error)
})

export function errorText(error) {
  const detail = error?.response?.data?.detail
  if (Array.isArray(detail)) return detail.map((d) => `${d.loc?.at(-1)}: ${d.msg}`).join('; ')
  return detail || error?.message || 'Request failed'
}

/** Run a request, show success or error, and return the data (or null on failure). */
export async function act(promise, success) {
  try {
    const { data } = await promise
    if (success) toast(success)
    return data
  } catch (error) {
    toast(errorText(error), 'error')
    return null
  }
}

/** Download a protected file (an <a href> could not send the Authorization header). */
export async function download(url, filename, params) {
  try {
    const { data } = await api.get(url, { params, responseType: 'blob' })
    const link = document.createElement('a')
    link.href = URL.createObjectURL(data)
    link.download = filename
    link.click()
    setTimeout(() => URL.revokeObjectURL(link.href), 5000)
  } catch (error) {
    toast(error?.response?.status ? `Download failed (${error.response.status})` : errorText(error), 'error')
  }
}

export default api
