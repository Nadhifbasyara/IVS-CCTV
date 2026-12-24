import type { BoxPacket } from './sync'

const BACKEND_WS_URL = 'ws://localhost:8000'
const RECONNECT_MS = 1000

/** Menerima paket kotak dan menyambung ulang sendiri. Mengembalikan fungsi untuk berhenti. */
export function connectBoxes(camera: string, onPacket: (packet: BoxPacket) => void): () => void {
  let stopped = false
  let ws: WebSocket
  let timer: ReturnType<typeof setTimeout> | undefined

  const connect = () => {
    ws = new WebSocket(`${BACKEND_WS_URL}/ws/boxes/${encodeURIComponent(camera)}`)
    ws.onmessage = (event) => onPacket(JSON.parse(event.data))
    ws.onclose = () => {
      if (!stopped) timer = setTimeout(connect, RECONNECT_MS)
    }
  }
  connect()

  return () => {
    stopped = true
    clearTimeout(timer)
    ws.close()
  }
}
