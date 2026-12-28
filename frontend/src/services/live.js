
import { create } from 'zustand'
import { useAuth } from '../store/auth'
import { toast } from '../store/toast'
import api from './api'

const API_URL = (
  import.meta.env.VITE_API_URL ||
  'https://droneguard-backend.onrender.com'
).replace(/\/$/, '')

const WS_URL = API_URL.replace(/^https:/, 'wss:').replace(/^http:/, 'ws:')

// One WebSocket for the whole app.
export const useLive = create(() => ({
  connected: false,
  versions: {},
  drones: {},
}))

let socket = null
let timer = null

export function connectLive() {
  disconnectLive()

  const open = () => {
    const token = useAuth.getState().accessToken
    if (!token) return

    const ws = new WebSocket(`${WS_URL}/ws`)
    socket = ws

    ws.onopen = () => {
      ws.send(JSON.stringify({ type: 'auth', token }))
    }

    ws.onmessage = ({ data }) => {
      try {
        const { topic, event, data: body } = JSON.parse(data)

        if (event === 'ready') {
          useLive.setState({ connected: true })
        }

        if (topic === 'system') return

        if (topic === 'telemetry') {
          useLive.setState((s) => ({
            drones: { ...s.drones, [body.id]: body },
          }))
          return
        }

        if (topic === 'alerts' && event === 'created') {
          toast(
            `${body.is_simulated ? 'SIMULATED ' : ''}${body.severity} alert: ${body.description}`,
            ['HIGH', 'CRITICAL'].includes(body.severity)
              ? 'error'
              : 'warning'
          )
        }

        useLive.setState((s) => ({
          versions: {
            ...s.versions,
            [topic]: (s.versions[topic] || 0) + 1,
          },
        }))
      } catch (error) {
        console.error('WebSocket message error:', error)
      }
    }

    ws.onclose = async (e) => {
      if (socket !== ws) return

      useLive.setState({ connected: false })

      if (e.code === 4401) {
        await api.get('/auth/me').catch(() => {})
      }

      timer = setTimeout(open, 3000)
    }

    ws.onerror = () => {
      ws.close()
    }
  }

  open()
}

export function disconnectLive() {
  clearTimeout(timer)

  const old = socket
  socket = null

  old?.close()

  useLive.setState({
    connected: false,
    drones: {},
  })
}
