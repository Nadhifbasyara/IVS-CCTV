import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { duration } from '../alerts/text'
import type { Customers, StoreInfo } from '../api/types'
import { useApi } from '../api/useApi'
import { DayPicker } from '../components/DayPicker'
import { useDay } from '../components/useDay'
import { useTitle } from '../components/useTitle'
import { HeatmapSection } from '../customers/Heatmap'
import { HourChart } from '../customers/HourChart'
import { total } from '../customers/hours'
import { useSession } from '../session/session'

const REFRESH_MS = 30_000

export function CustomersPage() {
  const { store } = useSession()
  useTitle(store && `Pelanggan · ${store.name}`)
  if (!store) return <p>Belum ada toko. Tambahkan toko lebih dulu.</p>
  return <StoreCustomers key={store.id} store={store} />
}

function StoreCustomers({ store }: { store: StoreInfo }) {
  const picker = useDay(store)
  const { data, updatedAt, error } = useApi<Customers>(`/stores/${store.id}/customers?day=${picker.day}`, REFRESH_MS)
  const observed = data && (total(data.hours, 'visitors') !== null || [...data.tables, ...data.queues].some((row) => row.observed))

  return (
    <div className="stack">
      <div className="page-title">
        <h1>Pelanggan</h1>
        {data?.sample && <span className="badge badge-sample">Data contoh</span>}
        <DayPicker {...picker} />
      </div>
      {error && (
        <p className="notice notice-error" role="alert">
          Data {data ? 'tidak bisa diperbarui' : 'tidak bisa dimuat'}. {error}.
        </p>
      )}
      {!data && !error && <p>Memuat data…</p>}
      {data && !observed && <p className="empty">Belum ada data pengunjung, meja, dan antrean pada hari ini.</p>}
      {data && updatedAt && observed && <Day data={data} now={updatedAt} timezone={store.timezone} />}
      <HeatmapSection storeId={store.id} day={picker.day} />
    </div>
  )
}

function Day({ data, now, timezone }: { data: Customers; now: Date; timezone: string }) {
  const visitors = total(data.hours, 'visitors')
  return (
    <>
      <p className="muted">Jumlah pengunjung dan yang kembali adalah perkiraan. Pegawai yang lewat pintu atau meja ikut terhitung. Lama di meja dan lama antre adalah nilai tengah.</p>
      <section aria-label="Pengunjung" className="customer-section">
        <h2>Pengunjung</h2>
        {visitors === null ? (
          <p className="muted">Tidak ada data pintu.</p>
        ) : (
          <>
            <p>
              {visitors} pengunjung, {total(data.hours, 'returning')} kembali, {data.out} keluar
            </p>
            <div className="panel">
              <HourChart hours={data.hours} now={now} timezone={timezone} />
            </div>
          </>
        )}
      </section>
      <section aria-label="Meja" className="customer-section">
        <h2>Meja</h2>
        {data.tables.length === 0 ? (
          <NoZone name="meja" />
        ) : (
          <Rows head={['Meja', 'Rombongan', 'Lama di meja', 'Terisi']}>
            {data.tables.map(({ zone_id, name, observed, visits, median_seconds, occupied_seconds, incomplete }) => (
              <Row key={zone_id} name={name} observed={observed} incomplete={incomplete}>
                {[visits, length(median_seconds), visits > 0 ? length(occupied_seconds) : '–']}
              </Row>
            ))}
          </Rows>
        )}
      </section>
      <section aria-label="Antrean" className="customer-section">
        <h2>Antrean</h2>
        {data.queues.length === 0 ? (
          <NoZone name="antrean" />
        ) : (
          <Rows head={['Antrean', 'Orang', 'Lama antre', 'Terlama']}>
            {data.queues.map(({ zone_id, name, observed, people, median_seconds, max_seconds, incomplete }) => (
              <Row key={zone_id} name={name} observed={observed} incomplete={incomplete}>
                {[people, length(median_seconds), length(max_seconds)]}
              </Row>
            ))}
          </Rows>
        )}
      </section>
    </>
  )
}

const length = (seconds: number | null) => (seconds === null ? '–' : duration(seconds * 1000))

const NoZone = ({ name }: { name: string }) => (
  <p className="muted">
    Belum ada zona {name}. <Link to="/pengaturan/kamera">Gambar zona</Link>
  </p>
)

function Rows({ head, children }: { head: string[]; children: ReactNode }) {
  return (
    <div className="table-scroll panel">
      <table>
        <thead>
          <tr>
            {head.map((title) => (
              <th key={title} scope="col">
                {title}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  )
}

type RowProps = { name: string; observed: boolean; incomplete: number; children: (string | number)[] }

function Row({ name, observed, incomplete, children }: RowProps) {
  return (
    <tr>
      <th scope="row">
        {name}
        {incomplete > 0 && <small className="muted">{incomplete} tidak lengkap, tidak masuk nilai tengah</small>}
      </th>
      {observed ? (
        children.map((value, index) => <td key={index}>{value}</td>)
      ) : (
        <td colSpan={children.length} className="muted">
          Tidak ada data
        </td>
      )}
    </tr>
  )
}
