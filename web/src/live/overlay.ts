import { BoxBuffer, type Box } from './sync'

export type SyncMode = 'exact' | 'fixed'

const EXACT_WAIT_MS = 5000

declare global {
  interface Window {
    __ivsDebug?: { mode: SyncMode; box: Box | null }
  }
}

function draw(canvas: HTMLCanvasElement, video: HTMLVideoElement, boxes: Box[]) {
  if (canvas.width !== video.videoWidth || canvas.height !== video.videoHeight) {
    canvas.width = video.videoWidth
    canvas.height = video.videoHeight
  }
  const ctx = canvas.getContext('2d')!
  ctx.clearRect(0, 0, canvas.width, canvas.height)
  ctx.strokeStyle = '#3ddc84'
  ctx.lineWidth = Math.max(2, canvas.width / 400)
  for (const { x, y, w, h } of boxes) {
    ctx.strokeRect(x * canvas.width, y * canvas.height, w * canvas.width, h * canvas.height)
  }
}

/**
 * Menggambar kotak pada setiap frame yang tampil. Mode `exact` memakai nomor RTP frame.
 * Browser yang tidak memberikannya beralih ke mode `fixed`, yaitu jeda tetap.
 */
export function startOverlay(options: {
  video: HTMLVideoElement
  canvas: HTMLCanvasElement
  buffer: BoxBuffer
  delayMs: () => number
  onFixedMode: () => void
}): () => void {
  const { video, canvas, buffer, delayMs, onFixedMode } = options
  const perFrame: boolean = 'requestVideoFrameCallback' in HTMLVideoElement.prototype
  let mode: SyncMode = 'exact'
  let firstFrameAt: number | null = null
  let handle = 0

  const show = (rtp: number | undefined) => {
    const now = performance.now()
    firstFrameAt ??= now
    if (rtp !== undefined) {
      mode = 'exact'
    } else if (mode === 'exact' && now - firstFrameAt > EXACT_WAIT_MS) {
      mode = 'fixed'
      onFixedMode()
    }

    let packet = null
    if (rtp !== undefined) packet = buffer.atRtp(rtp)
    else if (mode === 'fixed') packet = buffer.atTime((buffer.newest()?.t_ms ?? 0) - delayMs())
    const boxes = packet?.boxes ?? []
    draw(canvas, video, boxes)
    if (import.meta.env.DEV) window.__ivsDebug = { mode, box: boxes[0] ?? null }
  }

  const schedule = () => {
    handle = perFrame
      ? video.requestVideoFrameCallback((_, metadata) => {
          show(metadata.rtpTimestamp)
          schedule()
        })
      : requestAnimationFrame(() => {
          if (video.videoWidth > 0) show(undefined)
          schedule()
        })
  }
  schedule()

  return () => {
    if (perFrame) video.cancelVideoFrameCallback(handle)
    else cancelAnimationFrame(handle)
    canvas.getContext('2d')!.clearRect(0, 0, canvas.width, canvas.height)
  }
}
