import { useEffect, useRef, useState } from 'react'
import { api } from '../api/client'
import { connectBoxes } from './boxes'
import { startOverlay } from './overlay'
import { BoxBuffer } from './sync'
import { connectWhep, type LiveTicket } from './whep'

const RECONNECT_MS = 3000
const DEFAULT_DELAY_MS = 400

type Status = 'connecting' | 'live' | 'offline'

const delayKey = (cameraId: number) => `ivs.delayMs.${cameraId}`

function savedDelay(cameraId: number): number {
  const saved = localStorage.getItem(delayKey(cameraId))
  return saved === null ? DEFAULT_DELAY_MS : Number(saved)
}

/** Pasang `key={cameraId}` supaya pengaturan kamera lain tidak terbawa. */
export function LivePlayer({ cameraId, name }: { cameraId: number; name: string }) {
  const videoRef = useRef<HTMLVideoElement>(null)
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const [status, setStatus] = useState<Status>('connecting')
  const [approximate, setApproximate] = useState(false)
  const [delayMs, setDelayMs] = useState(() => savedDelay(cameraId))
  const delayRef = useRef(delayMs)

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
    })
    return () => {
      disconnect()
      stopOverlay()
    }
  }, [cameraId, status])

  const changeDelay = (value: number) => {
    delayRef.current = value
    setDelayMs(value)
    localStorage.setItem(delayKey(cameraId), String(value))
  }

  return (
    <figure className="live-player">
      <div className="live-stage">
        <video ref={videoRef} autoPlay muted playsInline />
        <canvas ref={canvasRef} />
        {status !== 'live' && (
          <p className="live-notice" role="status">
            {status === 'connecting' ? 'Menghubungkan ke kamera…' : 'Video tidak bisa dibuka. Mencoba lagi…'}
          </p>
        )}
      </div>
      <figcaption>{name}</figcaption>
      {approximate && (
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
