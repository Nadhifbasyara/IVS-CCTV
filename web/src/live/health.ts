import type { Camera } from '../api/types'

export type PlayerStatus = 'connecting' | 'live' | 'offline'
export type Health = { tone: 'online' | 'offline' | 'unknown'; text: string }

/** Menggabungkan status kamera dari server dengan yang dialami pemutar di perangkat ini. */
export function cameraHealth(camera: Camera, player?: PlayerStatus): Health {
  if (camera.status === 'offline') return { tone: 'offline', text: 'Terputus' }
  if (camera.status === 'online' && player === 'offline') return { tone: 'offline', text: 'Video gagal dibuka' }
  if (player === 'connecting') return { tone: 'unknown', text: 'Menghubungkan' }
  if (camera.status === 'online' || player === 'live') return { tone: 'online', text: 'Tersambung' }
  return { tone: 'unknown', text: 'Belum diketahui' }
}

/** Status yang gagal diperbarui tidak boleh tampak sebagai status sekarang. */
export const forgetStatus = (camera: Camera): Camera => ({ ...camera, status: 'unknown' })

export function playerNotice(camera: Camera, player: PlayerStatus): string | null {
  if (player === 'live') return null
  if (player === 'connecting') return 'Menghubungkan ke kamera…'
  if (camera.status === 'offline') return 'Kamera terputus. Mencoba lagi…'
  if (camera.status === 'online') return 'Kamera menyala, tetapi video tidak sampai ke perangkat ini. Mencoba lagi…'
  return 'Video tidak bisa dibuka. Mencoba lagi…'
}
