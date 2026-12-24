import type { Analytics, Camera, StoreInfo } from '../api/types'
import { cameraHealth, type PlayerStatus } from './health'

export type Players = Record<number, PlayerStatus | undefined>
export type Summary = { title: string; problems: { camera: Camera; text: string }[] }

/** Satu kalimat yang menjawab "ada yang perlu ditangani?", dengan daftar kamera yang bermasalah. */
export function summarize(cameras: Camera[], players: Players, analytics: Analytics | null): Summary {
  const problems = cameras
    .map((camera) => ({ camera, ...cameraHealth(camera, players[camera.id]) }))
    .filter(({ tone }) => tone === 'offline')
    .map(({ camera, text }) => ({ camera, text }))
  const dead = cameras.filter(({ status }) => status === 'offline')

  const title = () => {
    if (dead.length > 2) return `${dead.length} kamera tidak terpantau`
    if (dead.length > 0) return `${dead.map(({ name }) => name).join(' dan ')} tidak terpantau`
    if (problems.length > 1) return `${problems.length} video gagal dibuka di perangkat ini`
    if (problems.length === 1) return `Video ${problems[0].camera.name} gagal dibuka di perangkat ini`
    if (cameras.some(({ status }) => status === 'unknown')) return 'Status kamera belum diketahui'
    const subject = cameras.length === 1 ? cameras[0].name : 'Semua kamera'
    return `${subject} ${analytics === 'stopped' ? 'tersambung' : 'terpantau'}`
  }
  return { title: title(), problems }
}

/** Tanggal dan jam di toko, ditambah jam buka jika sudah diisi. */
export function storeClock(now: Date, { timezone, opens_at, closes_at }: StoreInfo): string {
  const date = now.toLocaleDateString('id-ID', { weekday: 'long', day: 'numeric', month: 'long', timeZone: timezone })
  const time = now.toLocaleTimeString('id-ID', { hour: '2-digit', minute: '2-digit', timeZone: timezone })
  const today = `${date}, ${time}`
  if (opens_at === null || closes_at === null) return today

  const short = (value: string) => value.slice(0, 5).replace(':', '.')
  const [opens, closes] = [short(opens_at), short(closes_at)]
  // Jam tutup yang lebih awal dari jam buka berarti lewat tengah malam.
  const open = opens < closes ? time >= opens && time < closes : time >= opens || time < closes
  return `${today} · ${open ? `Buka sampai ${closes}` : `Tutup, buka pukul ${opens}`}`
}
