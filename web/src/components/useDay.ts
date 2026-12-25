import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router'
import type { StoreInfo } from '../api/types'
import { businessDay, isDay } from './day'

const MINUTE = 60_000

/** Hari yang sedang dilihat, disimpan di alamat halaman supaya bisa dibagikan. */
export function useDay(store: StoreInfo) {
  const [params, setParams] = useSearchParams()
  // Halaman bisa dibiarkan terbuka sampai hari berganti.
  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), MINUTE)
    return () => clearInterval(timer)
  }, [])
  const today = businessDay(store, now)
  const asked = params.get('tanggal')
  const day = isDay(asked) && asked <= today ? asked : today
  const goTo = (next: string) => setParams(next === today ? {} : { tanggal: next }, { replace: true })
  return { day, today, goTo }
}
