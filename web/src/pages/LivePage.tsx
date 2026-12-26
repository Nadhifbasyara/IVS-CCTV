import { ArrowLeft, TriangleAlert } from 'lucide-react'
import { useCallback, useEffect, useState, type ComponentProps, type CSSProperties, type ReactNode } from 'react'
import { Link, NavLink, useOutletContext, useParams } from 'react-router'
import type { Camera, StoreInfo, WorkArea, Zone } from '../api/types'
import { useApi } from '../api/useApi'
import { CameraStatus } from '../components/CameraStatus'
import { PeopleCount } from '../components/PeopleCount'
import { StaleNotice } from '../components/StaleNotice'
import { useTitle } from '../components/useTitle'
import type { LayoutContext } from '../layout/AppLayout'
import { forgetStatus, type PlayerStatus } from '../live/health'
import { GRID_SIZES, gridPage, type GridSize } from '../live/layout'
import { LivePlayer } from '../live/LivePlayer'
import { storeClock, summarize, type Players, type Summary } from '../live/summary'
import { useCameraCount } from '../live/useCameraCount'
import { useSavedFlag } from '../live/useSavedFlag'
import { useSession } from '../session/session'

const REFRESH_MS = 10_000
const ZONES_REFRESH_MS = 30_000
const AREAS_REFRESH_MS = 5_000
const GRID_KEY = 'ivs.grid'

type OnStatus = (id: number, status: PlayerStatus | undefined) => void

export function LivePage() {
  const { store, user } = useSession()
  const { analytics, now } = useOutletContext<LayoutContext>()
  const { cameraId } = useParams()
  const { data, updatedAt, error, reload } = useApi<Camera[]>(store && `/stores/${store.id}/cameras`, REFRESH_MS)
  // Jika gagal diambil, video tetap berjalan tanpa zona.
  const { data: zones } = useApi<Zone[]>(store && `/stores/${store.id}/zones`, ZONES_REFRESH_MS)
  const { data: areas, updatedAt: areasAt, error: areasError } = useApi<WorkArea[]>(
    store && `/stores/${store.id}/work-areas`,
    AREAS_REFRESH_MS,
  )
  const [showBoxes, setShowBoxes] = useSavedFlag('ivs.showBoxes')
  const [showZones, setShowZones] = useSavedFlag('ivs.showZones')
  const [showNumbers, setShowNumbers] = useSavedFlag('ivs.showNumbers', false)
  const [players, setPlayers] = useState<Players>({})

  const onStatus = useCallback<OnStatus>(
    (id, status) => {
      setPlayers((all) => ({ ...all, [id]: status }))
      // Supaya segera jelas apakah kameranya yang mati atau hanya videonya yang tidak sampai.
      if (status === 'offline') void reload()
    },
    [reload],
  )

  const cameras = (data ?? [])
    .filter((camera) => camera.enabled)
    .map((camera) => (error ? forgetStatus(camera) : camera))
  const selected = cameras.find((camera) => camera.id === Number(cameraId))
  const summary = summarize(cameras, players, analytics)
  const warning = summary.problems.length > 0 ? `(${summary.problems.length} bermasalah) ` : ''
  useTitle(store && warning + (selected ? `${selected.name} · ${store.name}` : store.name))

  if (!store) return <p>Belum ada toko. Tambahkan toko lebih dulu.</p>
  if (!data) return <p>{error ?? 'Memuat kamera…'}</p>
  if (cameras.length === 0) {
    return (
      <div className="empty">
        <p>Belum ada kamera yang aktif di {store.name}.</p>
        {user.role === 'employee' ? (
          <p>Hubungi admin toko untuk menambahkannya.</p>
        ) : (
          <Link to="/pengaturan/kamera">Atur kamera</Link>
        )}
      </div>
    )
  }

  // Backend juga tidak mengirim nomornya ke pegawai.
  const mayNumber = user.role !== 'employee'
  const toggles = (
    <div className="view-toggles">
      <label className="check">
        <input type="checkbox" checked={showBoxes} onChange={(event) => setShowBoxes(event.target.checked)} />
        Kotak
      </label>
      <label className="check">
        <input type="checkbox" checked={showZones} onChange={(event) => setShowZones(event.target.checked)} />
        Zona
      </label>
      {mayNumber && (
        <label className="check" title="Nomor perkiraan. Satu orang bisa mendapat nomor lain setelah hilang dari gambar.">
          <input type="checkbox" checked={showNumbers} onChange={(event) => setShowNumbers(event.target.checked)} />
          Nomor
        </label>
      )}
    </div>
  )
  const view = (camera: Camera) => ({
    camera,
    zones: (zones ?? []).filter((zone) => zone.camera_id === camera.id),
    // Status lama tidak ditampilkan sebagai status sekarang.
    areas: (areas ?? []).map((area) => (areasError ? { ...area, status: 'unknown' as const } : area)),
    now: areasAt ?? now,
    showBoxes,
    showNumbers: mayNumber && showNumbers,
    showZones,
    onStatus,
  })

  return (
    <div className="live">
      {error && updatedAt && <StaleNotice since={updatedAt} />}
      {analytics === 'stopped' && (
        <p className="notice notice-error" role="status">
          Deteksi orang berhenti. Video tetap berjalan, tetapi orang tidak dihitung.
        </p>
      )}
      {!cameraId && (
        <CameraGrid key={store.id} store={store} cameras={cameras} summary={summary} toggles={toggles} view={view} />
      )}
      {cameraId && !selected && (
        <p>
          Kamera ini tidak ada di {store.name}. <Link to={`/live/${cameras[0].id}`}>Buka {cameras[0].name}</Link>
        </p>
      )}
      {selected && (
        <>
          <div className="live-bar">
            <Link className="back" to="/live">
              <ArrowLeft size={18} aria-hidden /> Semua kamera
            </Link>
            {toggles}
          </div>
          <h1 className="visually-hidden">{selected.name}</h1>
          <div className="live-single">
            <LivePlayer key={selected.id} {...view(selected)} showSpecs={user.role !== 'employee'} />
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

type GridProps = {
  store: StoreInfo
  cameras: Camera[]
  summary: Summary
  toggles: ReactNode
  view: (camera: Camera) => ComponentProps<typeof LivePlayer>
}

function CameraGrid({ store, cameras, summary, toggles, view }: GridProps) {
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
        {toggles}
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
          <LivePlayer key={camera.id} {...view(camera)} enlargeTo={`/live/${camera.id}`} />
        ))}
      </div>
    </>
  )
}
