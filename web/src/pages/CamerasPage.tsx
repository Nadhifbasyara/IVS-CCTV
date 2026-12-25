import { useState } from 'react'
import { Link } from 'react-router'
import { api } from '../api/client'
import type { AnalyticsModule, Camera } from '../api/types'
import { useApi } from '../api/useApi'
import { CameraStatus } from '../components/CameraStatus'
import { DialogForm } from '../components/DialogForm'
import { FormField } from '../components/FormField'
import { StaleNotice } from '../components/StaleNotice'
import { useTitle } from '../components/useTitle'
import { forgetStatus } from '../live/health'
import { useSession } from '../session/session'

const REFRESH_MS = 5000

type Open = { kind: 'add' } | { kind: 'edit' | 'delete'; camera: Camera }

export function CamerasPage() {
  const { store } = useSession()
  const { data: cameras, updatedAt, error, reload } = useApi<Camera[]>(store && `/stores/${store.id}/cameras`, REFRESH_MS)
  const [open, setOpen] = useState<Open | null>(null)
  useTitle(store && `Kamera · ${store.name}`)

  if (!store) return <p>Belum ada toko. Tambahkan toko lebih dulu.</p>
  const close = () => setOpen(null)
  const addButton = (
    <button className="primary" onClick={() => setOpen({ kind: 'add' })}>
      Tambah kamera
    </button>
  )

  return (
    <>
      <div className="page-title">
        <h1>Kamera {store.name}</h1>
        {cameras && cameras.length > 0 && addButton}
      </div>
      {error && (updatedAt ? <StaleNotice since={updatedAt} /> : <p className="notice notice-error">{error}</p>)}
      {!cameras && !error && <p>Memuat kamera…</p>}
      {cameras?.length === 0 && (
        <div className="empty">
          <p>Belum ada kamera di toko ini.</p>
          {addButton}
        </div>
      )}
      <ul className="rows">
        {cameras?.map((camera) => (
          <li key={camera.id}>
            <div>
              <strong>{camera.name}</strong>
              <div className="muted">{camera.host}</div>
            </div>
            <CameraStatus camera={error ? forgetStatus(camera) : camera} />
            <div className="actions">
              <Link className="button" to={`/pengaturan/kamera/${camera.id}/zona`} aria-label={`Zona ${camera.name}`}>
                Zona
              </Link>
              <button aria-label={`Ubah ${camera.name}`} onClick={() => setOpen({ kind: 'edit', camera })}>
                Ubah
              </button>
              <button
                className="danger"
                aria-label={`Hapus ${camera.name}`}
                onClick={() => setOpen({ kind: 'delete', camera })}
              >
                Hapus
              </button>
            </div>
          </li>
        ))}
      </ul>
      {open?.kind === 'add' && <CameraForm storeId={store.id} onClose={close} onSaved={reload} />}
      {open?.kind === 'edit' && (
        <CameraForm storeId={store.id} camera={open.camera} onClose={close} onSaved={reload} />
      )}
      {open?.kind === 'delete' && (
        <DialogForm
          title="Hapus kamera"
          submitLabel="Hapus kamera"
          danger
          onClose={close}
          onSubmit={async () => {
            await api('DELETE', `/cameras/${open.camera.id}`)
            await reload()
          }}
        >
          <p>Kamera “{open.camera.name}” akan dihapus dan tidak bisa dikembalikan. Zona di kamera ini dan riwayat pengunjung, meja, antrean, dan area kerjanya ikut terhapus. Riwayat alert tetap ada.</p>
        </DialogForm>
      )}
    </>
  )
}

const MODULES: { name: AnalyticsModule; label: string; off: string }[] = [
  { name: 'pelanggan', label: 'Analitik pelanggan', off: 'Pengunjung, meja, antrean, dan heatmap di kamera ini tidak dicatat lagi.' },
  { name: 'pegawai', label: 'Analitik pegawai', off: 'Status area kerja di kamera ini tidak dicatat lagi, dan alert area kosong tidak muncul.' },
]

type FormProps = { storeId: number; camera?: Camera; onClose: () => void; onSaved: () => Promise<void> }

function CameraForm({ storeId, camera, onClose, onSaved }: FormProps) {
  const [name, setName] = useState(camera?.name ?? '')
  const [url, setUrl] = useState('')
  const [enabled, setEnabled] = useState(camera?.enabled ?? true)

  const [modules, setModules] = useState(camera?.modules ?? [])

  const save = async () => {
    if (camera) {
      await api('PATCH', `/cameras/${camera.id}`, { name, enabled, modules, ...(url && { rtsp_url: url }) })
    } else {
      await api('POST', `/stores/${storeId}/cameras`, { name, rtsp_url: url })
    }
    await onSaved()
  }

  return (
    <DialogForm title={camera ? 'Ubah kamera' : 'Tambah kamera'} onClose={onClose} onSubmit={save}>
      <FormField label="Nama" value={name} onChange={setName} maxLength={100} required />
      <FormField
        label="Alamat kamera"
        hint={camera ? 'Kosongkan jika tidak diganti' : 'Contoh: rtsp://admin:sandi@192.168.1.10:554/1'}
        value={url}
        onChange={setUrl}
        autoComplete="off"
        spellCheck={false}
        required={!camera}
      />
      {camera && (
        <label className="check">
          <input type="checkbox" checked={enabled} onChange={(event) => setEnabled(event.target.checked)} />
          Kamera aktif
        </label>
      )}
      {camera &&
        MODULES.map(({ name: module, label, off }) => (
          <div key={module}>
            <label className="check">
              <input
                type="checkbox"
                checked={modules.includes(module)}
                onChange={({ target }) =>
                  setModules(target.checked ? [...modules, module] : modules.filter((item) => item !== module))
                }
              />
              {label}
            </label>
            {!modules.includes(module) && <small className="muted">{off} Riwayat lama tetap ada.</small>}
          </div>
        ))}
    </DialogForm>
  )
}
