import { useCallback, useEffect, useRef, useState } from 'react'
import { api, errorMessage } from './client'

/** Mengambil data dari `path`, dan mengulanginya tiap `everyMs` jika diisi. */
export function useApi<T>(path: string | null, everyMs?: number) {
  const [loaded, setLoaded] = useState<{ path: string; data: T } | null>(null)
  const [error, setError] = useState<string | null>(null)
  const latest = useRef(0)

  const reload = useCallback(async () => {
    if (path === null) return
    const request = ++latest.current
    try {
      const data = await api<T>('GET', path)
      if (request !== latest.current) return
      setLoaded({ path, data })
      setError(null)
    } catch (failure) {
      if (request === latest.current) setError(errorMessage(failure))
    }
  }, [path])

  const ignorePending = useCallback(() => {
    latest.current++
  }, [])

  useEffect(() => {
    // Data diambil dari server, jadi state memang baru berubah setelah jawabannya datang.
    // oxlint-disable-next-line react/set-state-in-effect
    void reload()
    const timer = everyMs ? setInterval(reload, everyMs) : undefined
    return () => {
      clearInterval(timer)
      ignorePending()
    }
  }, [reload, everyMs, ignorePending])

  // Data milik path lama, misalnya toko lain, tidak ikut ditampilkan.
  return { data: loaded?.path === path ? loaded.data : null, error, reload }
}
