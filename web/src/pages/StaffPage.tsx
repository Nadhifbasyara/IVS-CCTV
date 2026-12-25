import { ChevronLeft, ChevronRight } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router'
import { clock, duration, fullDate } from '../alerts/text'
import type { AreaHistory, StoreInfo, WorkAreaHistory } from '../api/types'
import { useApi } from '../api/useApi'
import { useTitle } from '../components/useTitle'
import { useSession } from '../session/session'
import { hourTicks, segments, shareOccupied } from '../staff/timeline'

const REFRESH_MS = 30_000
const MINUTE = 60_000

export function StaffPage() {
  const { store } = useSession()
  useTitle(store && `Pegawai · ${store.name}`)
  if (!store) return <p>Belum ada toko. Tambahkan toko lebih dulu.</p>
  return <StoreStaff key={store.id} store={store} />
}

/** Tanggal YYYY-MM-DD di zona waktu toko. */
const dayIn = (timezone: string, at: Date) => at.toLocaleDateString('sv-SE', { timeZone: timezone })

function shiftDay(day: string, by: number): string {
  const date = new Date(`${day}T00:00:00Z`)
  date.setUTCDate(date.getUTCDate() + by)
  return date.toISOString().slice(0, 10)
}

const isDay = (value: string | null): value is string =>
  value !== null && /^\d{4}-\d\d-\d\d$/.test(value) && !Number.isNaN(Date.parse(value))

function StoreStaff({ store }: { store: StoreInfo }) {
  const [params, setParams] = useSearchParams()
  // Halaman bisa dibiarkan terbuka sampai lewat tengah malam.
  const [today, setToday] = useState(() => dayIn(store.timezone, new Date()))
  useEffect(() => {
    const timer = setInterval(() => setToday(dayIn(store.timezone, new Date())), MINUTE)
    return () => clearInterval(timer)
  }, [store.timezone])
  const asked = params.get('tanggal')
  const day = isDay(asked) && asked <= today ? asked : today
  const { data, updatedAt, error } = useApi<WorkAreaHistory>(
    `/stores/${store.id}/work-areas/history?day=${day}`,
    REFRESH_MS,
  )
  const goTo = (next: string) => setParams(next === today ? {} : { tanggal: next }, { replace: true })
  const title = fullDate(new Date(`${day}T00:00:00Z`), 'UTC')

  return (
    <div className="staff">
      <div className="page-title">
        <h1>Pegawai</h1>
        {data?.sample && <span className="badge badge-sample">Data contoh</span>}
        <div className="day-picker">
          <button aria-label="Hari sebelumnya" onClick={() => goTo(shiftDay(day, -1))}>
            <ChevronLeft size={18} aria-hidden />
          </button>
          <span aria-live="polite">{title}</span>
          <button aria-label="Hari berikutnya" disabled={day === today} onClick={() => goTo(shiftDay(day, 1))}>
            <ChevronRight size={18} aria-hidden />
          </button>
        </div>
      </div>
      {error && (
        <p className="notice notice-error" role="alert">
          Data {data ? 'tidak bisa diperbarui' : 'tidak bisa dimuat'}. {error}.
        </p>
      )}
      {!data && !error && <p>Memuat data…</p>}
      {data && updatedAt && <Day history={data} now={updatedAt} timezone={store.timezone} />}
    </div>
  )
}

/** Di tepi, labelnya digeser ke dalam supaya tidak terpotong. */
const tickShift = (left: number) => `translateX(${left < 8 ? 0 : left > 92 ? -100 : -50}%)`

type DayProps = { history: WorkAreaHistory; now: Date; timezone: string }

function Day({ history, now, timezone }: DayProps) {
  if (history.areas.length === 0) {
    return <p className="empty">Belum ada area kerja. Gambar zona “Area kerja” lewat halaman Kamera.</p>
  }
  const [start, end] = [new Date(history.starts_at), new Date(history.ends_at)]
  const position = (at: Date) => ((at.getTime() - start.getTime()) / (end.getTime() - start.getTime())) * 100

  const events = history.areas
    .flatMap(({ name, periods }) => periods.filter(({ status }) => status === 'empty').map((period) => ({ name, ...period })))
    .map((event) => ({ ...event, ms: Date.parse(event.ended_at) - Date.parse(event.started_at) }))
    .sort((a, b) => b.started_at.localeCompare(a.started_at))
  const long = events.filter(({ ms }) => ms >= MINUTE)
  const short = events.length - long.length

  return (
    <>
      <ul className="timelines panel">
        {history.areas.map((area) => (
          <AreaRow key={area.zone_id} area={area} now={now} position={position} />
        ))}
        <li className="ticks" aria-hidden>
          {hourTicks(start, end).map((tick) => (
            <span key={tick.getTime()} style={{ left: `${position(tick)}%`, transform: tickShift(position(tick)) }}>
              {clock(tick.toISOString(), timezone)}
            </span>
          ))}
        </li>
      </ul>
      <p className="legend muted">
        <span className="swatch segment-occupied" /> Terisi
        <span className="swatch segment-empty" /> Kosong
        <span className="swatch segment-unknown" /> Tidak diketahui
      </p>
      <section aria-label="Kejadian kosong" className="staff-events">
        <h2>Kejadian kosong</h2>
        {long.length === 0 && <p className="muted">Tidak ada kejadian kosong selama 1 menit atau lebih.</p>}
        {long.length > 0 && (
          <ul className="rows">
            {long.map(({ name, started_at, ended_at, ms }) => (
              <li key={`${name}-${started_at}`}>
                <strong>{name}</strong>
                <span>
                  {clock(started_at, timezone)}–{clock(ended_at, timezone)}
                </span>
                <span className="muted">{duration(ms)}</span>
              </li>
            ))}
          </ul>
        )}
        {short > 0 && <p className="muted">{short} kejadian di bawah 1 menit tidak ditampilkan.</p>}
      </section>
    </>
  )
}

function AreaRow({ area, now, position }: { area: AreaHistory; now: Date; position: (at: Date) => number }) {
  const start = new Date(area.duty.starts_at)
  // Waktu yang belum terjadi dibiarkan kosong, bukan "tidak diketahui".
  const end = new Date(Math.max(start.getTime(), Math.min(Date.parse(area.duty.ends_at), now.getTime())))
  const share = shareOccupied(area)
  const unknownMs = end.getTime() - start.getTime() - (area.occupied_seconds + area.empty_seconds) * 1000
  const unknown = unknownMs >= MINUTE ? `tidak diketahui ${duration(unknownMs)}` : null
  const known = `terisi ${duration(area.occupied_seconds * 1000)}, kosong ${duration(area.empty_seconds * 1000)}`

  return (
    <li>
      <div className="timeline-head">
        <strong>{area.name}</strong>
        <span className={share === null ? 'muted' : undefined}>{share === null ? 'Belum ada data' : `terisi ${share}%`}</span>
      </div>
      <div
        className="timeline"
        role="img"
        aria-label={share === null ? `${area.name}: belum ada data` : `${area.name}: ${[known, unknown].filter(Boolean).join(', ')}`}
      >
        {share !== null && (
          <div className="timeline-duty" style={{ left: `${position(start)}%`, width: `${position(end) - position(start)}%` }}>
            {segments(area.periods, start, end).map(({ status, left, width }) => (
              <span key={left} className={`segment-${status}`} style={{ left: `${left}%`, width: `${width}%` }} />
            ))}
          </div>
        )}
      </div>
      {share !== null && unknown && <small className="muted">{unknown[0].toUpperCase() + unknown.slice(1)}</small>}
    </li>
  )
}
