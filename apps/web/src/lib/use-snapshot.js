import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../api.js'

export function useSnapshot(path, { token, interval = 0 } = {}) {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [lastUpdated, setLastUpdated] = useState(null)
  const active = useRef(null)
  const generation = useRef(0)

  const update = useCallback(next => {
    generation.current += 1
    setData(next)
    setError(null)
    setLastUpdated(new Date())
  }, [])

  const refresh = useCallback(async () => {
    if (!path || active.current) return
    const controller = new AbortController()
    active.current = controller
    const version = generation.current
    const timer = setTimeout(() => controller.abort(new Error('The connection timed out.')), 6000)
    try {
      const result = await api(path, { token, signal: controller.signal })
      if (generation.current === version) update(result)
    } catch (problem) {
      if (generation.current === version && (!controller.signal.aborted || controller.signal.reason?.name !== 'AbortError')) setError(problem)
    } finally {
      clearTimeout(timer)
      if (active.current === controller) active.current = null
    }
  }, [path, token, update])

  useEffect(() => {
    generation.current += 1
    setData(null)
    setError(null)
    setLastUpdated(null)
    refresh()
    return () => {
      generation.current += 1
      active.current?.abort()
      active.current = null
    }
  }, [refresh])

  useEffect(() => {
    if (!path || !interval) return
    function visibleRefresh() {
      if (document.visibilityState === 'visible') refresh()
    }
    const timer = setInterval(visibleRefresh, interval)
    document.addEventListener('visibilitychange', visibleRefresh)
    return () => {
      clearInterval(timer)
      document.removeEventListener('visibilitychange', visibleRefresh)
    }
  }, [path, interval, refresh])

  return { data, error, lastUpdated, refresh, update }
}
