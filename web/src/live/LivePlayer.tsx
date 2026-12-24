import { Maximize2 } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { api } from '../api/client'
import type { Camera } from '../api/types'
import { connectBoxes } from './boxes'
import { describeCount } from './count'
import { cameraHealth, playerNotice, type PlayerStatus } from './health'
import { startOverlay, type VideoInfo } from './overlay'
import { BoxBuffer } from './sync'
import { connectWhep, type LiveTicket } from './whep'

const RECONNECT_MS = 3000
const DEFAULT_DELAY_MS = 400

const delayKey = (cameraId: number) => `ivs.delayMs.${cameraId}`

function savedDelay(cameraId: number): number {
  const saved = localStorage.getItem(delayKey(cameraId))
  return saved === null ? DEFAULT_DELAY_MS : Number(saved)
}

type Props = {
  camera: Camera
  /** Fungsinya harus tetap sama di setiap render. */
  onStatus: (cameraId: number, status: PlayerStatus) => void
  /** Diisi di grid: seluruh video menjadi tautan untuk memperbesar. */
  enlargeTo?: string
}

/** Pasang `key={camera.id}` supaya pengaturan kamera lain tidak terbawa. */
export function LivePlayer({ camera, onStatus, enlargeTo }: Props) {
  const cameraId = camera.id
  const videoRef = useRef<HTMLVideoElement>(null)
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const [status, setStatus] = useState<PlayerStatus>('connecting')
  const [info, setInfo] = useState<VideoInfo | null>(null)
  const [approximate, setApproximate] = useState(false)
  const [delayMs, setDelayMs] = useState(() => savedDelay(cameraId))
  const delayRef = useRef(delayMs)

  useEffect(() => onStatus(cameraId, status), [onStatus, cameraId, status])

  useEffect(() => {
    const video = videoRef.current!
    const abort = new AbortController()
    let pc: RTCPeerConnection | null = null
    let timer: ReturnType<typeof setTimeout> | undefined

    const retry = () => {
      if (abort.signal.aborted) return
      pc?.close()
      pc = null
      setStatus('offline')
      clearTimeout(timer)
      timer = setTimeout(connect, RECONNECT_MS)
    }

    const connect = async () => {
      try {
        const ticket = await api<LiveTicket>('POST', `/cameras/${cameraId}/live`)
        const next = await connectWhep(ticket, video, abort.signal)
        pc = next
        const check = () => {
          if (next !== pc) return
          if (next.connectionState === 'connected') setStatus('live')
          if (next.connectionState === 'failed' || next.connectionState === 'closed') retry()
        }
        next.addEventListener('connectionstatechange', check)
        check()
      } catch {
        retry()
      }
    }

    void connect()
    return () => {
      abort.abort()
      clearTimeout(timer)
      pc?.close()
      video.srcObject = null
    }
  }, [cameraId])

  // Kotak hanya digambar selama video berjalan, supaya tidak tertinggal saat kamera putus.
  useEffect(() => {
    if (status !== 'live') return
    const buffer = new BoxBuffer()
    const disconnect = connectBoxes(cameraId, (packet) => buffer.push(packet))
    const stopOverlay = startOverlay({
      video: videoRef.current!,
      canvas: canvasRef.current!,
      buffer,
      delayMs: () => delayRef.current,
      onFixedMode: () => setApproximate(true),
      onInfo: setInfo,
    })
    return () => {
      disconnect()
      stopOverlay()
      setInfo(null)
    }
  }, [cameraId, status])

  const changeDelay = (value: number) => {
    delayRef.current = value
    setDelayMs(value)
    localStorage.setItem(delayKey(cameraId), String(value))
  }

  const health = cameraHealth(camera, status)
  const notice = playerNotice(camera, status)
  return (
    <figure className="live-player" aria-label={camera.name}>
      <div className="live-stage">
        <video ref={videoRef} autoPlay muted playsInline />
        <canvas ref={canvasRef} />
        {notice && (
          <p className="live-notice" role="status">
            {notice}
          </p>
        )}
        <div className="live-name">
          <span className={`dot dot-${health.tone}`} />
          <strong>{camera.name}</strong>
          <span className={health.tone === 'online' ? 'visually-hidden' : undefined}>{health.text}</span>
        </div>
        {info && (
          <p className={info.count ? 'live-count' : 'live-count live-count-unknown'}>{describeCount(info.count)}</p>
        )}
        {enlargeTo && <Link className="live-enlarge" to={enlargeTo} aria-label={`Perbesar ${camera.name}`} />}
      </div>
      <figcaption>
        <span>
          {info && `${info.width}×${info.height}`}
          {info?.fps != null && ` · ${info.fps} FPS`}
        </span>
        {enlargeTo && <Maximize2 size={16} aria-hidden />}
      </figcaption>
      {approximate && !enlargeTo && (
        <label className="live-delay">
          Sinkronisasi perkiraan: atur jeda jika kotak tidak pas
          <input
            type="range"
            min={0}
            max={2000}
            step={50}
            value={delayMs}
            onChange={(event) => changeDelay(Number(event.target.value))}
          />
          {delayMs} ms
        </label>
      )}
    </figure>
  )
}
