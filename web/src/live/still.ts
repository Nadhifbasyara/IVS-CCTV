import { api } from '../api/client'
import { connectWhep, type LiveTicket } from './whep'

const TIMEOUT_MS = 10_000

/** Mengambil satu gambar dari kamera, lalu menutup videonya. Gambarnya hanya ada di browser ini. */
export async function captureFrame(cameraId: number, signal: AbortSignal): Promise<HTMLCanvasElement> {
  const limit = AbortSignal.any([signal, AbortSignal.timeout(TIMEOUT_MS)])
  const stopped = new Promise<never>((_, reject) => {
    limit.addEventListener('abort', () => reject(limit.reason), { once: true })
  })
  const video = document.createElement('video')
  video.muted = true
  video.autoplay = true
  video.playsInline = true
  let pc: RTCPeerConnection | undefined
  const capture = async () => {
    // `loadeddata` belum cukup: frame-nya masih hitam jika langsung disalin.
    const shown = new Promise((resolve) => video.requestVideoFrameCallback(resolve))
    const ticket = await api<LiveTicket>('POST', `/cameras/${cameraId}/live`)
    pc = await connectWhep(ticket, video, limit)
    await video.play()
    await shown
    // createImageBitmap(video) bisa gagal untuk video WebRTC.
    const picture = document.createElement('canvas')
    picture.width = video.videoWidth
    picture.height = video.videoHeight
    picture.getContext('2d')!.drawImage(video, 0, 0)
    return picture
  }
  try {
    return await Promise.race([capture(), stopped])
  } finally {
    pc?.close()
    video.srcObject = null
  }
}
