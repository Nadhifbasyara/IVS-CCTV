import type { Alert, WorkArea } from '../api/types'

const MINUTE = 60_000

export function duration(ms: number): string {
  const minutes = Math.floor(ms / MINUTE)
  if (minutes < 1) return 'kurang dari 1 menit'
  if (minutes < 60) return `${minutes} menit`
  const rest = minutes % 60
  return `${Math.floor(minutes / 60)} jam${rest > 0 ? ` ${rest} menit` : ''}`
}

export const clock = (iso: string, timezone: string) =>
  new Date(iso).toLocaleTimeString('id-ID', { hour: '2-digit', minute: '2-digit', timeZone: timezone })

/** Contoh: "Kamis, 2 Januari 2020". */
export const fullDate = (at: Date, timezone: string) =>
  at.toLocaleDateString('id-ID', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', timeZone: timezone })

const withPrefix = (prefix: string, name: string) => (name.toLowerCase().startsWith(prefix.toLowerCase()) ? name : `${prefix} ${name}`)

function whatHappens({ kind, subject }: Alert): string {
  switch (kind) {
    case 'area_empty':
      return `${subject} kosong`
    case 'camera_offline':
      return `${withPrefix('Kamera', subject)} terputus`
    case 'queue_long':
      return `${withPrefix('Antrean', subject)} panjang`
  }
}

/** Contoh: "Kasir kosong 5 menit, sejak 14.02". Untuk alert yang selesai, lamanya sampai selesai. */
export function alertText(alert: Alert, now: Date, timezone: string): string {
  const { started_at, ended_at } = alert
  const lasted = duration((ended_at ? Date.parse(ended_at) : now.getTime()) - Date.parse(started_at))
  return `${whatHappens(alert)} ${lasted}, sejak ${clock(started_at, timezone)}`
}

export function endText({ kind, ended_at, end_reason }: Alert, timezone: string): string {
  if (ended_at === null || end_reason === null) return 'Masih berlangsung'
  const at = `pukul ${clock(ended_at, timezone)}`
  switch (end_reason) {
    case 'filled':
      return `Terisi kembali ${at}`
    case 'normal':
      return `Kembali normal ${at}`
    case 'online':
      return `Tersambung lagi ${at}`
    case 'unknown':
      return `Status tidak diketahui sejak ${clock(ended_at, timezone)}`
    case 'off_duty':
      return `${kind === 'area_empty' ? 'Jam kerja selesai' : 'Toko tutup'} ${at}`
    case 'removed':
      return `${kind === 'camera_offline' ? 'Kamera dihapus atau' : 'Zona dihapus atau kameranya'} dinonaktifkan ${at}`
  }
}

/** `seen` null berarti halaman baru dibuka: alert yang sudah ada tidak dibunyikan. */
export const newAlerts = (seen: ReadonlySet<number> | null, open: Alert[]): Alert[] =>
  seen === null ? [] : open.filter(({ id }) => !seen.has(id))

export function areaText({ name, status, since }: WorkArea, now: Date): string {
  if (status === 'unknown' || since === null) return `${name}: tidak diketahui`
  return status === 'occupied' ? `${name}: terisi` : `${name}: kosong ${duration(now.getTime() - Date.parse(since))}`
}
