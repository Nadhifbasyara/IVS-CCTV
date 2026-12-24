import { ArrowLeft, TriangleAlert } from 'lucide-react'
import { useCallback, useEffect, useState, type CSSProperties } from 'react'
import { Link, NavLink, useOutletContext, useParams } from 'react-router'
import type { Camera, StoreInfo } from '../api/types'
import { useApi } from '../api/useApi'
import { CameraStatus } from '../components/CameraStatus'
import { PeopleCount } from '../components/PeopleCount'
import type { LayoutContext } from '../layout/AppLayout'
import type { PlayerStatus } from '../live/health'
import { GRID_SIZES, gridPage, type GridSize } from '../live/layout'
import { LivePlayer } from '../live/LivePlayer'
import { storeClock, summarize, type Players, type Summary } from '../live/summary'
import { useCameraCount } from '../live/useCameraCount'
import { useSession } from '../session/session'

const REFRESH_MS = 10_000
const GRID_KEY = 'ivs.grid'

const clock = new Intl.DateTimeFormat('id-ID', { hour: '2-digit', minute: '2-digit' })

type OnStatus = (id: number, status: PlayerStatus | undefined) => void

export function LivePage() {
  const { store, user } = useSession()
  const { analytics } = useOutletContext<LayoutContext>()
  const { cameraId } = useParams()
  const { data, updatedAt, error, reload } = useApi<Camera[]>(store && `/stores/${store.id}/cameras`, REFRESH_MS)
  const [players, setPlayers] = useState<Players>({})

  const onStatus = useCallback<OnStatus>(
    (id, status) => {
      setPlayers((all) => ({ ...all, [id]: status }))
      // Supaya segera jelas apakah kameranya yang mati atau hanya videonya yang tidak sampai.
      if (status === 'offline') void reload()
    },
    [reload],
  )

  // Status lama tidak boleh tampak sebagai status sekarang.
  const cameras = (data ?? [])
    .filter((camera) => camera.enabled)
    .map((camera): Camera => (error ? { ...camera, status: 'unknown' } : camera))
  const selected = cameras.find((camera) => camera.id === Number(cameraId))
  const summary = summarize(cameras, players, analytics)
  const warning = summary.problems.length > 0 ? `(${summary.problems.length} bermasalah) ` : ''
  useTitle(store && warning + (selected ? `${selected.name} · ${store.name}` : store.name))

  if (!store) return <p>Belum ada toko. Tambahkan toko lebih dulu.</p>
  if (!data) return <p>{error ?? 'Memuat kamera…'}</p>
  if (cameras.length === 0) return <p>Belum ada kamera yang aktif di {store.name}.</p>

  return (
    <div className="live">
      {error && updatedAt && (
        <p className="notice notice-error" role="status">
          Status kamera tidak bisa diperbarui sejak {clock.format(updatedAt)}
        </p>
      )}
      {analytics === 'stopped' && (
        <p className="notice notice-error" role="status">
          Deteksi orang berhenti. Video tetap berjalan, tetapi orang tidak dihitung.
        </p>
      )}
      {!cameraId && <CameraGrid key={store.id} store={store} cameras={cameras} summary={summary} onStatus={onStatus} />}
      {cameraId && !selected && (
        <p>
          Kamera ini tidak ada di {store.name}. <Link to={`/live/${cameras[0].id}`}>Buka {cameras[0].name}</Link>
        </p>
      )}
      {selected && (
        <>
          <Link className="back" to="/live">
            <ArrowLeft size={18} aria-hidden /> Semua kamera
          </Link>
          <h1 className="visually-hidden">{selected.name}</h1>
          <div className="live-single">
            <LivePlayer
              key={selected.id}
              camera={selected}
              onStatus={onStatus}
              showSpecs={user.role !== 'employee'}
            />
            <nav className="camera-list" aria-label="Kamera">
              {cameras.map((camera) => (
                <NavLink key={camera.id} to={`/live/${camera.id}`}>
                  <span>{camera.name}</span>
                  {/* Angka kamera yang dibuka sudah ada di videonya. */}
                  {camera !== selected && camera.status === 'online' && <CameraCount cameraId={camera.id} />}
                  <CameraStatus camera={camera} player={players[camera.id]} quiet />
                </NavLink>
              ))}
            </nav>
          </div>
        </>
      )}
    </div>
  )
}

function useTitle(title: string | null) {
  useEffect(() => {
    if (title === null) return
    const before = document.title
    document.title = title
    return () => {
      document.title = before
    }
  }, [title])
}

function CameraCount({ cameraId }: { cameraId: number }) {
  const count = useCameraCount(cameraId)
  return count === undefined ? null : <PeopleCount count={count} />
}

function StoreClock({ store }: { store: StoreInfo }) {
  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 1000)
    return () => clearInterval(timer)
  }, [])
  return <p className="muted">{storeClock(now, store)}</p>
}

type GridProps = { store: StoreInfo; cameras: Camera[]; summary: Summary; onStatus: OnStatus }

function CameraGrid({ store, cameras, summary, onStatus }: GridProps) {
  const [size, setSize] = useState(() => Number(localStorage.getItem(GRID_KEY)) as GridSize)
  const [wantedPage, setPage] = useState(0)
  const { columns, rows, pages, page, first, shown, featured } = gridPage(cameras, size, wantedPage)

  const changeSize = (value: GridSize) => {
    localStorage.setItem(GRID_KEY, String(value))
    setSize(value)
    setPage(0)
  }

  return (
    <>
      <header className="live-head">
        <div className="live-state">
          <h1>
            {summary.problems.length > 0 && <TriangleAlert className="alert-icon" size={24} aria-hidden />}
            {summary.title}
          </h1>
          <StoreClock store={store} />
        </div>
        {pages > 1 && (
          <div className="pager">
            <button disabled={page === 0} onClick={() => setPage(page - 1)}>
              Sebelumnya
            </button>
            <span>
              {first + 1}–{first + shown.length} dari {cameras.length}
            </span>
            <button disabled={page === pages - 1} onClick={() => setPage(page + 1)}>
              Berikutnya
            </button>
          </div>
        )}
        {cameras.length > 1 && (
          <label className="grid-size">
            Susunan
            <select value={size} onChange={(event) => changeSize(Number(event.target.value) as GridSize)}>
              {GRID_SIZES.map(({ value, label }) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
        )}
        {summary.problems.length > 0 && (
          <ul className="problems">
            {summary.problems.map(({ camera, text }) => (
              <li key={camera.id}>
                <Link to={`/live/${camera.id}`}>
                  {camera.name}: {text}
                </Link>
              </li>
            ))}
          </ul>
        )}
      </header>
      <div
        className={featured ? 'live-grid featured' : 'live-grid'}
        style={{ '--columns': columns, '--rows': rows } as CSSProperties}
      >
        {shown.map((camera) => (
          <LivePlayer key={camera.id} camera={camera} onStatus={onStatus} enlargeTo={`/live/${camera.id}`} />
        ))}
      </div>
    </>
  )
}
