import { api } from '../api/client'
import type { BoxPacket } from './sync'

const RECONNECT_MS = 1000
const POLICY_VIOLATION = 1008

/** Menerima paket kotak dan menyambung ulang sendiri. Mengembalikan fungsi untuk berhenti. */
export function connectBoxes(cameraId: number, onPacket: (packet: BoxPacket) => void): () => void {
  let stopped = false
  let ws: WebSocket
  let timer: ReturnType<typeof setTimeout> | undefined

  const connect = () => {
    ws = new WebSocket(`/ws/boxes/${cameraId}`)
    ws.onmessage = (event) => onPacket(JSON.parse(event.data))
    ws.onclose = ({ code }) => {
      if (stopped) return
      // Hak dicabut. Jika loginnya ikut berakhir, jawaban 401 membawa pengguna ke halaman login.
      if (code === POLICY_VIOLATION) api('GET', '/me').catch(() => {})
      timer = setTimeout(connect, RECONNECT_MS)
    }
  }
  connect()

  return () => {
    stopped = true
    clearTimeout(timer)
    ws.close()
  }
}
