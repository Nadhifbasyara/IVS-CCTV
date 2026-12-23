import { useEffect, useRef, useState } from 'react'
import { connectWhep, whepUrl } from './whep'

const RECONNECT_MS = 3000

type Status = 'connecting' | 'live' | 'offline'

export function LivePlayer({ camera }: { camera: string }) {
  const videoRef = useRef<HTMLVideoElement>(null)
  const [status, setStatus] = useState<Status>('connecting')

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
        const next = await connectWhep(whepUrl(camera), video, abort.signal)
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
  }, [camera])

  return (
    <figure className="live-player">
      <div className="live-stage">
        <video ref={videoRef} autoPlay muted playsInline />
        {status !== 'live' && (
          <p className="live-notice" role="status">
            {status === 'connecting' ? 'Menghubungkan ke kamera…' : 'Video tidak bisa dibuka. Mencoba lagi…'}
          </p>
        )}
      </div>
      <figcaption>Kamera {camera}</figcaption>
    </figure>
  )
}
