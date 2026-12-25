import type { ReactNode } from 'react'
import { Link, useOutletContext } from 'react-router'
import { alertText, fullDate } from '../alerts/text'
import type { StoreInfo, Summary, ZoneKind } from '../api/types'
import { useApi } from '../api/useApi'
import { useTitle } from '../components/useTitle'
import { HourChart } from '../customers/HourChart'
import type { LayoutContext } from '../layout/AppLayout'
import { useSession } from '../session/session'

const REFRESH_MS = 10_000

export function SummaryPage() {
  const { store } = useSession()
  useTitle(store && `Ringkasan · ${store.name}`)
  if (!store) return <p>Belum ada toko. Tambahkan toko lebih dulu.</p>
  return <StoreSummary key={store.id} store={store} />
}

function StoreSummary({ store }: { store: StoreInfo }) {
  const { alerts, alertsLoaded, now } = useOutletContext<LayoutContext>()
  const { data, updatedAt, error } = useApi<Summary>(`/stores/${store.id}/summary`, REFRESH_MS)

  return (
    <div className="stack">
      <div className="page-title">
        <h1>Ringkasan</h1>
        {data?.sample && <span className="badge badge-sample">Data contoh</span>}
        {data && <span className="page-day">{fullDate(new Date(`${data.day}T00:00:00Z`), 'UTC')}</span>}
      </div>
      {error && (
        <p className="notice notice-error" role="alert">
          Data {data ? 'tidak bisa diperbarui' : 'tidak bisa dimuat'}. {error}.
        </p>
      )}
      {!data && !error && <p>Memuat data…</p>}
      {data && <Numbers summary={data} />}
      <section aria-label="Perlu ditindaklanjuti" className="customer-section">
        <h2>Perlu ditindaklanjuti</h2>
        {alerts.length === 0 && (
          <p className="muted">
            {alertsLoaded ? 'Tidak ada yang perlu ditindaklanjuti.' : 'Belum diketahui, karena alert belum dimuat.'}
          </p>
        )}
        {alerts.length > 0 && (
          <ul className="rows">
            {alerts.map((alert) => (
              <li key={alert.id}>
                <strong>{alertText(alert, now, store.timezone)}</strong>
                {alert.sample && <span className="badge badge-sample">Data contoh</span>}
                {alert.camera_id !== null && (
                  <Link className="button" to={`/live/${alert.camera_id}`}>
                    Lihat kamera
                  </Link>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>
      {data && updatedAt && !data.missing.includes('door') && (
        <section aria-label="Pengunjung per jam" className="customer-section">
          <h2>Pengunjung per jam</h2>
          <div className="panel">
            <HourChart hours={data.hours} now={updatedAt} timezone={store.timezone} />
          </div>
        </section>
      )}
    </div>
  )
}

const ZONE_NAME: Record<ZoneKind, string> = { door: 'pintu', table: 'meja', queue: 'antrean', work_area: 'area kerja' }

function Numbers({ summary: { visitors, tables, queue, areas, missing } }: { summary: Summary }) {
  const unknown = (count: number) => count > 0 && <span className="muted">{count} tidak diketahui</span>
  const part = (count: number, { total, unknown: hidden }: { total: number; unknown: number }) =>
    hidden === total ? null : (
      <>
        <strong>{count}</strong> dari {total}
      </>
    )
  return (
    <div className="numbers">
      <NumberCard title="Pengunjung" zone="door" missing={missing}>
        {visitors !== null && <strong>{visitors}</strong>}
      </NumberCard>
      <NumberCard title="Meja terisi" zone="table" missing={missing} note={tables.unknown < tables.total && unknown(tables.unknown)}>
        {part(tables.occupied, tables)}
      </NumberCard>
      <NumberCard
        title="Antrean"
        zone="queue"
        missing={missing}
        note={
          queue.unknown > 0 &&
          queue.unknown < queue.zones && <span className="muted">{queue.unknown} antrean tidak diketahui</span>
        }
      >
        {queue.people !== null && (
          <>
            <strong>{queue.people}</strong> orang
          </>
        )}
      </NumberCard>
      <NumberCard title="Area kosong" zone="work_area" missing={missing} note={areas.unknown < areas.total && unknown(areas.unknown)}>
        {part(areas.empty, areas)}
      </NumberCard>
    </div>
  )
}

type CardProps = { title: string; zone: ZoneKind; missing: ZoneKind[]; note?: ReactNode; children: ReactNode }

/** Tanpa zona atau tanpa data, kartunya menjelaskan sebabnya dan tidak pernah menulis 0. */
function NumberCard({ title, zone, missing, note, children }: CardProps) {
  const { user } = useSession()
  const undrawn = missing.includes(zone)
  return (
    <div className="panel number-card" role="group" aria-label={title}>
      <span>{title}</span>
      {undrawn ? (
        <span className="muted">
          Belum ada zona {ZONE_NAME[zone]}. {user.role !== 'employee' && <Link to="/pengaturan/kamera">Gambar zona</Link>}
        </span>
      ) : children ? (
        <span className="number">{children}</span>
      ) : (
        <span className="muted">Tidak ada data</span>
      )}
      {!undrawn && note}
    </div>
  )
}
