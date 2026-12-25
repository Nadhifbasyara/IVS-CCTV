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

const cameraName = (name: string) => (name.toLowerCase().startsWith('kamera') ? name : `Kamera ${name}`)

/** Contoh: "Kasir kosong 5 menit, sejak 14.02". Untuk alert yang selesai, lamanya sampai selesai. */
export function alertText({ kind, subject, started_at, ended_at }: Alert, now: Date, timezone: string): string {
  const lasted = duration((ended_at ? Date.parse(ended_at) : now.getTime()) - Date.parse(started_at))
  const what = kind === 'area_empty' ? `${subject} kosong` : `${cameraName(subject)} terputus`
  return `${what} ${lasted}, sejak ${clock(started_at, timezone)}`
}

export function endText({ kind, ended_at, end_reason }: Alert, timezone: string): string {
  if (ended_at === null || end_reason === null) return 'Masih berlangsung'
  const at = `pukul ${clock(ended_at, timezone)}`
  const area = kind === 'area_empty'
  switch (end_reason) {
    case 'filled':
      return `Terisi kembali ${at}`
    case 'online':
      return `Tersambung lagi ${at}`
    case 'unknown':
      return `Status tidak diketahui sejak ${clock(ended_at, timezone)}`
    case 'off_duty':
      return `${area ? 'Jam kerja selesai' : 'Toko tutup'} ${at}`
    case 'removed':
      return `${area ? 'Zona dihapus atau kameranya' : 'Kamera dihapus atau'} dinonaktifkan ${at}`
  }
}

/** `seen` null berarti halaman baru dibuka: alert yang sudah ada tidak dibunyikan. */
export const newAlerts = (seen: ReadonlySet<number> | null, open: Alert[]): Alert[] =>
  seen === null ? [] : open.filter(({ id }) => !seen.has(id))

export function areaText({ name, status, since }: WorkArea, now: Date): string {
  if (status === 'unknown' || since === null) return `${name}: tidak diketahui`
  return status === 'occupied' ? `${name}: terisi` : `${name}: kosong ${duration(now.getTime() - Date.parse(since))}`
}
