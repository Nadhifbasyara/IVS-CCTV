import type { StoreInfo } from '../api/types'

/** Tanggal YYYY-MM-DD di zona waktu toko. */
const dayIn = (timezone: string, at: Date) => at.toLocaleDateString('sv-SE', { timeZone: timezone })

export function shiftDay(day: string, by: number): string {
  const date = new Date(`${day}T00:00:00Z`)
  date.setUTCDate(date.getUTCDate() + by)
  return date.toISOString().slice(0, 10)
}

export const isDay = (value: string | null): value is string =>
  value !== null && /^\d{4}-\d\d-\d\d$/.test(value) && !Number.isNaN(Date.parse(value))

/** Toko yang buka sampai lewat tengah malam masih menghitung hari sebelumnya. Sama dengan `business_day` di server. */
export function businessDay({ opens_at, closes_at, timezone }: Pick<StoreInfo, 'opens_at' | 'closes_at' | 'timezone'>, now: Date) {
  const today = dayIn(timezone, now)
  if (opens_at === null || closes_at === null || opens_at <= closes_at) return today
  const time = now.toLocaleTimeString('sv-SE', { timeZone: timezone })
  return time < closes_at ? shiftDay(today, -1) : today
}
