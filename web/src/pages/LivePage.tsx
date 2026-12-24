import { NavLink, useParams } from 'react-router'
import { useApi } from '../api/useApi'
import type { Camera } from '../api/types'
import { CameraStatus } from '../components/CameraStatus'
import { LivePlayer } from '../live/LivePlayer'
import { useSession } from '../session/session'

const REFRESH_MS = 10_000

export function LivePage() {
  const { store } = useSession()
  const { cameraId } = useParams()
  const { data, error } = useApi<Camera[]>(store && `/stores/${store.id}/cameras`, REFRESH_MS)

  if (!store) return <p>Belum ada toko. Tambahkan toko lebih dulu.</p>
  if (!data) return <p>{error ?? 'Memuat kamera…'}</p>

  const cameras = data.filter((camera) => camera.enabled)
  if (cameras.length === 0) return <p>Belum ada kamera yang aktif di {store.name}.</p>
  const selected = cameraId ? cameras.find((camera) => camera.id === Number(cameraId)) : cameras[0]

  return (
    <div className="live">
      <h1 className="visually-hidden">Live</h1>
      {selected ? (
        <LivePlayer key={selected.id} cameraId={selected.id} name={selected.name} />
      ) : (
        <p>Kamera ini tidak ada di {store.name}. Pilih kamera lain.</p>
      )}
      <nav className="camera-list" aria-label="Kamera">
        {cameras.map((camera) => (
          <NavLink
            key={camera.id}
            to={`/live/${camera.id}`}
            className={camera.id === selected?.id ? 'active' : undefined}
          >
            <span>{camera.name}</span>
            <CameraStatus camera={camera} />
          </NavLink>
        ))}
      </nav>
    </div>
  )
}
