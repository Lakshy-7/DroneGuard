import { useCallback, useEffect, useRef, useState } from 'react'
import api, { errorText } from '../services/api'
import { useLive } from '../services/live'

/** GET `url`; refetches when params change or a WebSocket event arrives on one of `topics`. */
export default function useFetch(url, { params, topics = [], interval } = {}) {
  const [state, setState] = useState({ data: null, error: null, loading: true })
  const version = useLive((s) => topics.map((t) => s.versions[t] || 0).join('.'))
  const key = url + JSON.stringify(params || {})
  const latest = useRef(0)
  const reload = useCallback(async () => {
    const mine = ++latest.current
    try {
      const { data } = await api.get(url, { params })
      if (mine === latest.current) setState({ data, error: null, loading: false })
    } catch (e) {
      if (mine === latest.current) setState((s) => ({ ...s, error: errorText(e), loading: false }))
    }
  }, [key]) // eslint-disable-line
  useEffect(() => { reload() }, [reload, version])
  useEffect(() => {
    if (!interval) return undefined
    const id = setInterval(reload, interval)
    return () => clearInterval(id)
  }, [reload, interval])
  return { ...state, reload }
}

/** Drone list from REST, overlaid with live telemetry. */
export function useDrones() {
  const list = useFetch('/drones')
  const live = useLive((s) => s.drones)
  return { ...list, data: (list.data || []).map((d) => ({ ...d, ...live[d.id] })) }
}
