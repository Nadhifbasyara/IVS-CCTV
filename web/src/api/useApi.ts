import { useCallback, useEffect, useRef, useState } from 'react'
import { api, errorMessage } from './client'

/**
 * Mengambil data dari `path`, dan mengulanginya tiap `everyMs` jika diisi.
 * Jika `error` dan `data` sama-sama terisi, datanya sudah lama: terakhir berhasil pada `updatedAt`.
 */
export function useApi<T>(path: string | null, everyMs?: number) {
  const [loaded, setLoaded] = useState<{ path: string; data: T; at: Date } | null>(null)
  const [error, setError] = useState<string | null>(null)
  const sent = useRef(0)
  const settled = useRef(0)

  const reload = useCallback(async () => {
    if (path === null) return
    const request = ++sent.current
    // Jawaban yang datang terlambat tidak menimpa jawaban yang lebih baru.
    const isNews = () => {
      if (request <= settled.current) return false
      settled.current = request
      return true
    }
    try {
      const data = await api<T>('GET', path)
      if (!isNews()) return
      setLoaded({ path, data, at: new Date() })
      setError(null)
    } catch (failure) {
      if (isNews()) setError(errorMessage(failure))
    }
  }, [path])

  const ignorePending = useCallback(() => {
    settled.current = sent.current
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

  /** Memasukkan perubahan yang sudah diterima server, tanpa mengambil ulang. */
  const update = useCallback(
    (change: (data: T) => T) => {
      // Jawaban yang masih di jalan belum memuat perubahan ini.
      ignorePending()
      setLoaded((old) => (old?.path === path ? { ...old, data: change(old.data) } : old))
    },
    [path, ignorePending],
  )

  // Data milik path lama, misalnya toko lain, tidak ikut ditampilkan.
  const current = loaded?.path === path ? loaded : null
  return { data: current?.data ?? null, updatedAt: current?.at ?? null, error, reload, update }
}
