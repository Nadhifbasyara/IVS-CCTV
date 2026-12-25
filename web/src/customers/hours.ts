import { clock } from '../alerts/text'
import type { Hour } from '../api/types'

export function total(hours: Hour[], what: 'visitors' | 'returning'): number | null {
  const known = hours.map((hour) => hour[what]).filter((value) => value !== null)
  return known.length === 0 ? null : known.reduce((sum, value) => sum + value, 0)
}

/** Batas atas sumbu: 4, 10, 20, 40, 100, 200, dan seterusnya. */
export function niceMax(value: number): number {
  for (let scale = 1; ; scale *= 10) {
    for (const step of [4, 10, 20]) if (value <= step * scale) return step * scale
  }
}

export const hasStarted = ({ starts_at }: Hour, now: Date) => Date.parse(starts_at) <= now.getTime()

export function chartText(hours: Hour[], now: Date, timezone: string): string {
  const known = hours.filter(({ visitors }) => visitors !== null)
  if (known.length === 0) return 'Pengunjung per jam: belum ada data.'
  const top = known.reduce((best, hour) => (hour.visitors! > best.visitors! ? hour : best))
  const most = top.visitors
    ? `paling ramai pukul ${clock(top.starts_at, timezone)} dengan ${top.visitors} orang.`
    : 'tidak ada pengunjung.'
  const unknown = hours.filter((hour) => hour.visitors === null && hasStarted(hour, now)).length
  return `Pengunjung per jam: ${most}${unknown > 0 ? ` ${unknown} jam tanpa data.` : ''}`
}
