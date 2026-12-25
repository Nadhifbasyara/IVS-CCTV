import { useState } from 'react'
import { Link, useOutletContext } from 'react-router'
import { alertText, endText, fullDate } from '../alerts/text'
import { api, errorMessage } from '../api/client'
import type { Alert, StoreInfo } from '../api/types'
import { useApi } from '../api/useApi'
import { useTitle } from '../components/useTitle'
import type { LayoutContext } from '../layout/AppLayout'
import { useSession } from '../session/session'

const REFRESH_MS = 10_000
const PAGE = 50

export function AlertsPage() {
  const { store } = useSession()
  useTitle(store && `Alert · ${store.name}`)
  if (!store) return <p>Belum ada toko. Tambahkan toko lebih dulu.</p>
  return <StoreAlerts key={store.id} store={store} />
}

/** Digabung menurut id. Yang di `newer` menang, karena lebih baru diambil. */
function merge(older: Alert[], newer: Alert[]): Alert[] {
  const all = new Map([...older, ...newer].map((alert) => [alert.id, alert]))
  return [...all.values()].sort((a, b) => b.id - a.id)
}

function StoreAlerts({ store }: { store: StoreInfo }) {
  const { user } = useSession()
  const { alerts, unread, reloadUnread, now } = useOutletContext<LayoutContext>()
  const path = `/stores/${store.id}/alerts`
  const { data, error, reload } = useApi<Alert[]>(path, REFRESH_MS)
  const [older, setOlder] = useState<Alert[]>([])
  const [complete, setComplete] = useState(false)
  const [busy, setBusy] = useState(false)
  const [failure, setFailure] = useState<string | null>(null)

  if (!data) return <p>{error ?? 'Memuat alert…'}</p>
  const all = merge(older, data)
  const history = all.filter(({ ended_at }) => ended_at !== null)
  const hasMore = !complete && (older.length > 0 || data.length === PAGE)

  const run = async (action: () => Promise<void>) => {
    setBusy(true)
    setFailure(null)
    try {
      await action()
    } catch (reason) {
      setFailure(errorMessage(reason))
    } finally {
      setBusy(false)
    }
  }
  const more = () =>
    run(async () => {
      const page = await api<Alert[]>('GET', `${path}?before=${all[all.length - 1].id}`)
      setOlder(merge(all, page))
      setComplete(page.length < PAGE)
    })
  const markRead = () =>
    run(async () => {
      const up_to = Math.max(...all.map(({ id }) => id))
      await api('POST', `${path}/read`, { up_to })
      const read_at = new Date().toISOString()
      setOlder((items) => items.map((alert) => ({ ...alert, read_at: alert.read_at ?? read_at })))
      await Promise.all([reload(), reloadUnread()])
    })

  const days = new Map<string, Alert[]>()
  for (const alert of history) {
    const day = fullDate(new Date(alert.started_at), store.timezone)
    days.set(day, [...(days.get(day) ?? []), alert])
  }
  return (
    <div className="alerts">
      <div className="page-title">
        <h1>Alert</h1>
        {user.role !== 'employee' && unread > 0 && all.length > 0 && (
          <button disabled={busy} onClick={markRead}>
            Tandai sudah dibaca
          </button>
        )}
      </div>
      {(failure ?? error) && (
        <p className="notice notice-error" role="alert">
          {failure ?? error}
        </p>
      )}
      {all.length === 0 && alerts.length === 0 && (
        <p className="empty">Belum ada alert. Area kerja yang kosong terlalu lama, antrean yang panjang, dan kamera yang terputus akan tampil di sini.</p>
      )}
      {alerts.length > 0 && (
        <section aria-label="Masih berlangsung">
          <h2>Masih berlangsung</h2>
          <AlertRows alerts={alerts} now={now} timezone={store.timezone} />
        </section>
      )}
      {history.length > 0 && (
        <section aria-label="Riwayat">
          <h2>Riwayat</h2>
          {[...days].map(([day, items]) => (
            <div key={day} className="alert-day">
              <h3>{day}</h3>
              <AlertRows alerts={items} now={now} timezone={store.timezone} />
            </div>
          ))}
        </section>
      )}
      {hasMore && (
        <button disabled={busy} onClick={more}>
          Muat lagi
        </button>
      )}
    </div>
  )
}

function AlertRows({ alerts, now, timezone }: { alerts: Alert[]; now: Date; timezone: string }) {
  return (
    <ul className="rows">
      {alerts.map((alert) => (
        <li key={alert.id}>
          <div>
            <strong>{alertText(alert, now, timezone)}</strong>
            <div className="muted">{endText(alert, timezone)}</div>
          </div>
          {alert.read_at === null && <span className="badge">Belum dibaca</span>}
          {alert.telegram_failed && <span className="badge badge-stopped">Telegram gagal terkirim</span>}
          {alert.sample && <span className="badge badge-sample">Data contoh</span>}
          {alert.ended_at === null && alert.camera_id !== null && (
            <Link className="button" to={`/live/${alert.camera_id}`}>
              Lihat kamera
            </Link>
          )}
        </li>
      ))}
    </ul>
  )
}
