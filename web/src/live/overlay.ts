import { PeopleCounter, type Count } from './count'
import { isSample, type Box, type BoxBuffer, type BoxPacket } from './sync'

export type SyncMode = 'exact' | 'fixed'

/** `count` null berarti orang sedang tidak terhitung, `fps` null berarti browser tidak memberitahunya. */
export type VideoInfo = { count: Count | null; width: number; height: number; fps: number | null }

const EXACT_WAIT_MS = 5000
const INFO_MS = 1000
const SILENT_MS = 2000

declare global {
  interface Window {
    __ivsDebug?: { mode: SyncMode; box: Box | null }
  }
}

const NUMBER_PX = 14

/** Nomor orang di dalam sudut kiri atas kotaknya, supaya tetap terlihat di tepi gambar. */
function drawNumbers(ctx: CanvasRenderingContext2D, boxes: Box[], pixel: number, color: string) {
  const size = NUMBER_PX * pixel
  const gap = 4 * pixel
  ctx.font = `600 ${size}px system-ui, sans-serif`
  ctx.textBaseline = 'middle'
  for (const { x, y, person } of boxes) {
    if (person === null) continue
    const text = String(person)
    const left = Math.max(x, 0) * ctx.canvas.width
    const top = Math.max(y, 0) * ctx.canvas.height
    ctx.fillStyle = 'rgb(0 0 0 / 0.75)'
    ctx.fillRect(left, top, ctx.measureText(text).width + 2 * gap, size + gap)
    ctx.fillStyle = color
    ctx.fillText(text, left + gap, top + (size + gap) / 2)
  }
}

function draw(canvas: HTMLCanvasElement, video: HTMLVideoElement, boxes: Box[], numbered: Box[]) {
  if (canvas.width !== video.videoWidth || canvas.height !== video.videoHeight) {
    canvas.width = video.videoWidth
    canvas.height = video.videoHeight
  }
  const ctx = canvas.getContext('2d')!
  ctx.clearRect(0, 0, canvas.width, canvas.height)
  // Tebalnya 2 piksel di layar, berapa pun video diperkecil. Tepi gelap supaya terlihat di latar terang.
  const pixel = canvas.width / (canvas.clientWidth || canvas.width)
  const detected = getComputedStyle(canvas).color
  const strokes = [
    { color: 'rgb(0 0 0 / 0.65)', width: 4 * pixel },
    { color: detected, width: 2 * pixel },
  ]
  for (const { color, width } of strokes) {
    ctx.strokeStyle = color
    ctx.lineWidth = width
    for (const { x, y, w, h } of boxes) {
      ctx.strokeRect(x * canvas.width, y * canvas.height, w * canvas.width, h * canvas.height)
    }
  }
  drawNumbers(ctx, numbered, pixel, detected)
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
  /** Jika mati, orang tetap dihitung. */
  showBoxes: () => boolean
  showNumbers: () => boolean
  onFixedMode: () => void
  /** Dipanggil tiap detik. */
  onInfo: (info: VideoInfo) => void
}): () => void {
  const { video, canvas, buffer, delayMs, showBoxes, showNumbers, onFixedMode, onInfo } = options
  const perFrame: boolean = 'requestVideoFrameCallback' in HTMLVideoElement.prototype
  let mode: SyncMode = 'exact'
  let firstFrameAt: number | null = null
  let handle = 0
  const people = new PeopleCounter()
  let sample = false
  let newest: BoxPacket | null = null
  let newestAt = 0
  let frames = 0
  let countedFrom = performance.now()

  /** Paket untuk mode `fixed`. Setelah aliran kotak diam, paket terakhir tidak dipakai terus. */
  const delayedPacket = (now: number) => {
    if (buffer.newest() !== newest) {
      newest = buffer.newest()
      newestAt = now
    }
    if (newest === null || now - newestAt > SILENT_MS) return null
    return buffer.atTime(newest.t_ms - delayMs())
  }

  const show = (rtp: number | undefined) => {
    const now = performance.now()
    firstFrameAt ??= now
    if (rtp !== undefined) {
      mode = 'exact'
    } else if (mode === 'exact' && now - firstFrameAt > EXACT_WAIT_MS) {
      mode = 'fixed'
      onFixedMode()
    }

    let packet: BoxPacket | null = null
    if (rtp !== undefined) packet = buffer.atRtp(rtp)
    else if (mode === 'fixed') packet = delayedPacket(now)
    const boxes = packet?.boxes ?? []
    if (packet) sample = isSample(packet.source)
    people.add(now, packet && boxes.length)
    frames++
    draw(canvas, video, showBoxes() ? boxes : [], showNumbers() ? boxes : [])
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

  const infoTimer = setInterval(() => {
    const now = performance.now()
    const count = people.value(now)
    onInfo({
      count: count === null ? null : { people: count, sample },
      width: video.videoWidth,
      height: video.videoHeight,
      fps: perFrame ? Math.round((frames * 1000) / (now - countedFrom)) : null,
    })
    frames = 0
    countedFrom = now
  }, INFO_MS)

  return () => {
    clearInterval(infoTimer)
    if (perFrame) video.cancelVideoFrameCallback(handle)
    else cancelAnimationFrame(handle)
    canvas.getContext('2d')!.clearRect(0, 0, canvas.width, canvas.height)
    if (import.meta.env.DEV) window.__ivsDebug = undefined
  }
}
