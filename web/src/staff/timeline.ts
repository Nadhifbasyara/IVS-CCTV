import type { AreaHistory, AreaPeriod } from '../api/types'

const HOUR = 3_600_000
const MAX_TICKS = 6

export type Segment = { status: 'occupied' | 'empty' | 'unknown'; left: number; width: number }

/** Bagian garis waktu dari `start` sampai `end`, dalam persen. Celah berarti tidak diketahui. */
export function segments(periods: AreaPeriod[], start: Date, end: Date): Segment[] {
  const [from, to] = [start.getTime(), end.getTime()]
  const parts: Segment[] = []
  let reached = from
  const add = (status: Segment['status'], until: number) => {
    if (until <= reached) return
    parts.push({ status, left: ((reached - from) / (to - from)) * 100, width: ((until - reached) / (to - from)) * 100 })
    reached = until
  }
  for (const { status, started_at, ended_at } of periods) {
    add('unknown', Math.min(Date.parse(started_at), to))
    add(status, Math.min(Date.parse(ended_at), to))
  }
  add('unknown', to)
  return parts
}

type Seconds = Pick<AreaHistory, 'occupied_seconds' | 'empty_seconds'>

/** Persen waktu terisi, atau null jika belum ada data. 0 dan 100 hanya jika memang tepat. */
export function shareOccupied({ occupied_seconds, empty_seconds }: Seconds): number | null {
  const known = occupied_seconds + empty_seconds
  if (known === 0) return null
  if (occupied_seconds === 0 || empty_seconds === 0) return occupied_seconds === 0 ? 0 : 100
  return Math.min(99, Math.max(1, Math.round((occupied_seconds / known) * 100)))
}

/** Jam bulat untuk sumbu waktu. */
export function hourTicks(start: Date, end: Date): Date[] {
  for (const step of [1, 2, 3, 4, 6, 12]) {
    const ticks: Date[] = []
    for (let at = Math.ceil(start.getTime() / (step * HOUR)) * step * HOUR; at <= end.getTime(); at += step * HOUR) {
      ticks.push(new Date(at))
    }
    if (ticks.length <= MAX_TICKS) return ticks
  }
  return []
}
