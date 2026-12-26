import { Maximize2 } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { api } from '../api/client'
import type { Camera, WorkArea, Zone } from '../api/types'
import { PeopleCount } from '../components/PeopleCount'
import { ZoneLayer } from '../zones/ZoneLayer'
import { connectBoxes } from './boxes'
import { cameraHealth, playerNotice, type PlayerStatus } from './health'
import { startOverlay, type VideoInfo } from './overlay'
import { BoxBuffer } from './sync'
import { connectWhep, type LiveTicket } from './whep'

const RECONNECT_MS = 3000
const FIRST_FRAME_MS = 10_000
const DEFAULT_DELAY_MS = 400

const delayKey = (cameraId: number) => `ivs.delayMs.${cameraId}`

function savedDelay(cameraId: number): number {
  const saved = localStorage.getItem(delayKey(cameraId))
  return saved === null ? DEFAULT_DELAY_MS : Number(saved)
}

type Props = {
  camera: Camera
  zones: Zone[]
  areas: WorkArea[]
  /** Waktu status area terakhir diambil. */
  now: Date
  showBoxes: boolean
  /** Nomor orang dari Re-ID. */
  showNumbers: boolean
  showZones: boolean
  /** Fungsinya harus tetap sama di setiap render. */
  onStatus: (cameraId: number, status: PlayerStatus | undefined) => void
  /** Diisi di grid: seluruh video menjadi tautan untuk memperbesar. */
  enlargeTo?: string
  /** Resolusi dan FPS, untuk yang mengurus kamera. */
  showSpecs?: boolean
}

/** Pasang `key={camera.id}` supaya pengaturan kamera lain tidak terbawa. */
export function LivePlayer({
  camera,
  zones,
  areas,
  now,
  showBoxes,
  showNumbers,
  showZones,
  onStatus,
  enlargeTo,
  showSpecs,
}: Props) {
  const cameraId = camera.id
  const videoRef = useRef<HTMLVideoElement>(null)
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const [status, setStatus] = useState<PlayerStatus>('connecting')
  const [info, setInfo] = useState<VideoInfo | null>(null)
  const [approximate, setApproximate] = useState(false)
  const [delayMs, setDelayMs] = useState(() => savedDelay(cameraId))
  const delayRef = useRef(delayMs)
  const showBoxesRef = useRef(showBoxes)
  const showNumbersRef = useRef(showNumbers)

  useEffect(() => {
    showBoxesRef.current = showBoxes
  }, [showBoxes])
  useEffect(() => {
    showNumbersRef.current = showNumbers
  }, [showNumbers])
  useEffect(() => onStatus(cameraId, status), [onStatus, cameraId, status])
  useEffect(() => () => onStatus(cameraId, undefined), [onStatus, cameraId])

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

    // Tersambung saja belum cukup: tanpa gambar, layar hitam bisa disangka ruangan kosong.
    const showFrame = () => {
      if (pc?.connectionState !== 'connected' || video.readyState < HTMLMediaElement.HAVE_CURRENT_DATA) return
      clearTimeout(timer)
      setStatus('live')
    }

    const connect = async () => {
      try {
        const ticket = await api<LiveTicket>('POST', `/cameras/${cameraId}/live`)
        const next = await connectWhep(ticket, video, abort.signal)
        pc = next
        const check = () => {
          if (next !== pc) return
          if (next.connectionState === 'connected') {
            clearTimeout(timer)
            timer = setTimeout(retry, FIRST_FRAME_MS)
            showFrame()
          }
          if (next.connectionState === 'failed' || next.connectionState === 'closed') retry()
        }
        next.addEventListener('connectionstatechange', check)
        check()
      } catch {
        retry()
      }
    }

    video.addEventListener('loadeddata', showFrame)
    void connect()
    return () => {
      abort.abort()
      video.removeEventListener('loadeddata', showFrame)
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
      showBoxes: () => showBoxesRef.current,
      showNumbers: () => showNumbersRef.current,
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
      <div className={health.tone === 'offline' ? 'live-stage live-stage-offline' : 'live-stage'}>
        <video ref={videoRef} autoPlay muted playsInline />
        <canvas ref={canvasRef} />
        {showZones && info && info.width > 0 && (
          <ZoneLayer
            zones={zones}
            areas={areas}
            now={now}
            width={info.width}
            height={info.height}
            labels={!enlargeTo}
          />
        )}
        {notice && (
          <p className="live-notice" role="status">
            {notice}
          </p>
        )}
        <div className="live-name">
          <span className={`dot dot-${health.tone}`} />
          <strong>{camera.name}</strong>
          <span className={health.tone === 'online' || status === 'connecting' ? 'visually-hidden' : `status status-${health.tone}`}>
            {health.text}
          </span>
        </div>
        {info && (
          <p className="live-count">
            <PeopleCount count={info.count} />
          </p>
        )}
        {enlargeTo && <Maximize2 className="live-enlarge-icon" size={28} aria-hidden />}
        {enlargeTo && <Link className="live-enlarge" to={enlargeTo} aria-label={`Perbesar ${camera.name}`} />}
      </div>
      {showSpecs && info && (
        <figcaption>
          {info.width}×{info.height}
          {info.fps !== null && ` · ${info.fps} FPS`}
        </figcaption>
      )}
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
