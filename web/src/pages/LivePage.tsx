import { ArrowLeft } from 'lucide-react'
import { useCallback, useState, type CSSProperties } from 'react'
import { Link, NavLink, useOutletContext, useParams } from 'react-router'
import type { Camera } from '../api/types'
import { useApi } from '../api/useApi'
import { CameraStatus } from '../components/CameraStatus'
import type { LayoutContext } from '../layout/AppLayout'
import { cameraHealth, type PlayerStatus } from '../live/health'
import { GRID_SIZES, gridPage, type GridSize } from '../live/layout'
import { LivePlayer } from '../live/LivePlayer'
import { useSession } from '../session/session'

const REFRESH_MS = 10_000
const GRID_KEY = 'ivs.grid'

const clock = new Intl.DateTimeFormat('id-ID', { hour: '2-digit', minute: '2-digit' })

export function LivePage() {
  const { store } = useSession()
  const { analytics } = useOutletContext<LayoutContext>()
  const { cameraId } = useParams()
  const { data, updatedAt, error, reload } = useApi<Camera[]>(store && `/stores/${store.id}/cameras`, REFRESH_MS)
  const [players, setPlayers] = useState<Record<number, PlayerStatus>>({})

  const onStatus = useCallback(
    (id: number, status: PlayerStatus) => {
      setPlayers((all) => ({ ...all, [id]: status }))
      // Supaya segera jelas apakah kameranya yang mati atau hanya videonya yang tidak sampai.
      if (status === 'offline') void reload()
    },
    [reload],
  )

  if (!store) return <p>Belum ada toko. Tambahkan toko lebih dulu.</p>
  if (!data) return <p>{error ?? 'Memuat kamera…'}</p>

  // Status lama tidak boleh tampak sebagai status sekarang.
  const cameras = data
    .filter((camera) => camera.enabled)
    .map((camera): Camera => (error ? { ...camera, status: 'unknown' } : camera))
  if (cameras.length === 0) return <p>Belum ada kamera yang aktif di {store.name}.</p>
  const selected = cameras.find((camera) => camera.id === Number(cameraId))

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
      {!cameraId && <CameraGrid key={store.id} cameras={cameras} onStatus={onStatus} />}
      {cameraId && !selected && (
        <p>
          Kamera ini tidak ada di {store.name}. <Link to={`/live/${cameras[0].id}`}>Buka {cameras[0].name}</Link>
        </p>
      )}
      {selected && (
        <>
          <div className="live-toolbar">
            <Link className="back" to="/live">
              <ArrowLeft size={18} aria-hidden /> Semua kamera
            </Link>
            <h1 className="visually-hidden">{selected.name}</h1>
          </div>
          <div className="live-single">
            <LivePlayer key={selected.id} camera={selected} onStatus={onStatus} />
            <nav className="camera-list" aria-label="Kamera">
              {cameras.map((camera) => (
                <NavLink key={camera.id} to={`/live/${camera.id}`}>
                  <span>{camera.name}</span>
                  <CameraStatus camera={camera} player={camera === selected ? players[camera.id] : undefined} />
                </NavLink>
              ))}
            </nav>
          </div>
        </>
      )}
      <CameraSummary cameras={cameras} />
    </div>
  )
}

type GridProps = { cameras: Camera[]; onStatus: (id: number, status: PlayerStatus) => void }

function CameraGrid({ cameras, onStatus }: GridProps) {
  const [size, setSize] = useState(() => Number(localStorage.getItem(GRID_KEY)) as GridSize)
  const [wantedPage, setPage] = useState(0)
  const { columns, rows, pages, page, first, shown } = gridPage(cameras, size, wantedPage)

  const changeSize = (value: GridSize) => {
    localStorage.setItem(GRID_KEY, String(value))
    setSize(value)
    setPage(0)
  }

  return (
    <>
      <div className="live-toolbar">
        <h1>Live</h1>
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
      </div>
      <div className="live-grid" style={{ '--columns': columns, '--rows': rows } as CSSProperties}>
        {shown.map((camera) => (
          <LivePlayer key={camera.id} camera={camera} onStatus={onStatus} enlargeTo={`/live/${camera.id}`} />
        ))}
      </div>
    </>
  )
}

/** Kamera yang mati tetap disebut, juga saat videonya ada di halaman grid lain. */
function CameraSummary({ cameras }: { cameras: Camera[] }) {
  const known = cameras.filter((camera) => camera.status !== 'unknown')
  const offline = known.filter((camera) => cameraHealth(camera).tone === 'offline')
  return (
    <footer className="live-summary">
      {known.length === cameras.length
        ? `${cameras.length - offline.length} dari ${cameras.length} kamera tersambung`
        : 'Status kamera belum diketahui'}
      {offline.length > 0 && (
        <span className="status-offline">Terputus: {offline.map((camera) => camera.name).join(', ')}</span>
      )}
    </footer>
  )
}
