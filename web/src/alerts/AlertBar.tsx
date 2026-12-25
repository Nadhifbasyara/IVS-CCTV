import { TriangleAlert, Volume2 } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import type { Alert } from '../api/types'
import { canPlay, play } from './sound'
import { alertText, newAlerts } from './text'

const SHOWN = 3

type Props = { open: Alert[]; now: Date; timezone: string }

/** Pasang `key={store.id}`, supaya alert toko lain tidak dianggap baru. */
export function AlertBar({ open, now, timezone }: Props) {
  const seen = useRef<Set<number> | null>(null)
  const [blocked, setBlocked] = useState(false)
  const [announced, setAnnounced] = useState('')
  const any = open.length > 0

  useEffect(() => {
    const fresh = newAlerts(seen.current, open)
    seen.current = new Set([...(seen.current ?? []), ...open.map(({ id }) => id)])
    if (fresh.length === 0) return
    let current = true
    void play().then((played) => {
      if (!current) return
      setBlocked(!played)
      setAnnounced(fresh.map((alert) => alertText(alert, new Date(), timezone)).join('. '))
    })
    return () => {
      current = false
    }
  }, [open, timezone])

  // Klik pertama di mana saja membuka izin suara.
  useEffect(() => {
    if (!any) return
    let current = true
    const check = () => void canPlay().then((allowed) => current && setBlocked(!allowed))
    check()
    window.addEventListener('pointerup', check)
    window.addEventListener('keyup', check)
    return () => {
      current = false
      window.removeEventListener('pointerup', check)
      window.removeEventListener('keyup', check)
    }
  }, [any])

  return (
    <>
      {/* Hanya alert baru yang dibacakan, bukan menit yang terus bertambah. */}
      <p className="visually-hidden" role="status">
        {announced}
      </p>
      {any && (
        <section className="alert-bar" aria-label="Alert terbuka">
          <ul>
            {open.slice(0, SHOWN).map((alert) => (
              <li key={alert.id}>
                <TriangleAlert className="alert-icon" size={18} aria-hidden />
                <span>{alertText(alert, now, timezone)}</span>
                {alert.camera_id !== null && <Link to={`/live/${alert.camera_id}`}>Lihat kamera</Link>}
              </li>
            ))}
          </ul>
          {(open.length > SHOWN || blocked) && (
            <div className="alert-more">
              {open.length > SHOWN && <Link to="/alert">dan {open.length - SHOWN} lainnya</Link>}
              {blocked && (
                <button onClick={() => void play().then((played) => setBlocked(!played))}>
                  <Volume2 size={18} aria-hidden /> Nyalakan suara
                </button>
              )}
            </div>
          )}
        </section>
      )}
    </>
  )
}
