import { ArrowLeft } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import { api, ApiError } from '../api/client'
import type { Camera, Zone, ZoneKind } from '../api/types'
import { useApi } from '../api/useApi'
import { DialogForm } from '../components/DialogForm'
import { FormField } from '../components/FormField'
import { useSubmit } from '../components/useSubmit'
import { useTitle } from '../components/useTitle'
import { captureFrame } from '../live/still'
import { useSession } from '../session/session'
import { canFinish, finish, flip, undo, type Draft } from '../zones/draft'
import { KIND_LABEL } from '../zones/shape'
import { ZoneEditor } from '../zones/ZoneEditor'

const KINDS = Object.keys(KIND_LABEL) as ZoneKind[]

export function ZonesPage() {
  const { store } = useSession()
  const { cameraId } = useParams()
  const { data: cameras, error } = useApi<Camera[]>(store && `/stores/${store.id}/cameras`)
  const camera = cameras?.find(({ id }) => id === Number(cameraId))
  useTitle(store && `Zona ${camera?.name ?? ''} · ${store.name}`)

  if (!store) return <p>Belum ada toko. Tambahkan toko lebih dulu.</p>
  if (!cameras) return <p>{error ?? 'Memuat kamera…'}</p>
  if (!camera) {
    return (
      <p>
        Kamera ini tidak ada di {store.name}. <Link to="/pengaturan/kamera">Lihat daftar kamera</Link>
      </p>
    )
  }
  return <CameraZones key={camera.id} storeId={store.id} camera={camera} />
}

/** Gambar diam dari kamera. `retake` mengambilnya lagi tanpa membuang gambar yang lama. */
function useStill(cameraId: number) {
  const [attempt, setAttempt] = useState(0)
  const [image, setImage] = useState<HTMLCanvasElement | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(true)

  useEffect(() => {
    const abort = new AbortController()
    captureFrame(cameraId, abort.signal)
      .then((frame) => {
        if (abort.signal.aborted) return
        setImage(frame)
        setBusy(false)
      })
      .catch((failure) => {
        if (abort.signal.aborted) return
        setError(failure instanceof ApiError ? failure.message : 'Videonya tidak sampai ke perangkat ini')
        setBusy(false)
      })
    return () => abort.abort()
  }, [cameraId, attempt])

  const retake = () => {
    setBusy(true)
    setError(null)
    setAttempt(attempt + 1)
  }
  return { image, error, busy, retake }
}

/** Isian formulir untuk area kerja dan antrean. */
type Settings = { queueLimit: string; alertMinutes: string; waitSeconds: string; followStore: boolean; starts: string; ends: string }
type Editing = { id: number | null; name: string; draft: Draft; settings: Settings }

const NEW_SETTINGS: Settings = { queueLimit: '5', alertMinutes: '5', waitSeconds: '10', followStore: true, starts: '', ends: '' }

const settingsOf = (zone: Zone): Settings => ({
  queueLimit: String(zone.queue_limit),
  alertMinutes: String(zone.alert_after_minutes),
  waitSeconds: String(zone.empty_after_seconds),
  followStore: zone.starts_at === null,
  starts: zone.starts_at?.slice(0, 5) ?? '',
  ends: zone.ends_at?.slice(0, 5) ?? '',
})

const workAreaBody = ({ alertMinutes, waitSeconds, followStore, starts, ends }: Settings) => ({
  alert_after_minutes: Number(alertMinutes),
  empty_after_seconds: Number(waitSeconds),
  starts_at: followStore ? null : starts,
  ends_at: followStore ? null : ends,
})

function CameraZones({ storeId, camera }: { storeId: number; camera: Camera }) {
  const { data, error, reload, update } = useApi<Zone[]>(`/stores/${storeId}/zones`)
  const still = useStill(camera.id)
  const [editing, setEditing] = useState<Editing | null>(null)
  const [saving, setSaving] = useState(false)
  const [deleting, setDeleting] = useState<Zone | null>(null)
  const zones = data?.filter((zone) => zone.camera_id === camera.id)

  const start = (kind: ZoneKind) => setEditing({ id: null, name: '', draft: { kind, points: [], closed: false }, settings: NEW_SETTINGS })
  const change = (edit: (draft: Draft) => Draft) => {
    // Yang sedang dikirim tidak boleh berbeda dari yang terlihat.
    if (!saving) setEditing((current) => current && { ...current, draft: edit(current.draft) })
  }
  const cancel = () => setEditing(null)

  const canCancel = editing !== null && !saving
  useEffect(() => {
    if (!canCancel) return
    const onKey = ({ key }: KeyboardEvent) => key === 'Escape' && setEditing(null)
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [canCancel])

  const save = async ({ id, name, draft: { kind, points }, settings }: Editing) => {
    const extra =
      kind === 'work_area' ? workAreaBody(settings) : kind === 'queue' ? { queue_limit: Number(settings.queueLimit) } : {}
    setSaving(true)
    try {
      const saved =
        id === null
          ? await api<Zone>('POST', `/cameras/${camera.id}/zones`, { name, kind, points, ...extra })
          : await api<Zone>('PATCH', `/zones/${id}`, { name, points, ...extra })
      update((all) => [...all.filter((zone) => zone.id !== saved.id), saved].sort((a, b) => a.name.localeCompare(b.name)))
      setEditing(null)
    } finally {
      setSaving(false)
    }
  }

  return (
    <>
      <Link className="back" to="/pengaturan/kamera">
        <ArrowLeft size={18} aria-hidden /> Kamera
      </Link>
      <div className="page-title">
        <h1>Zona {camera.name}</h1>
        {still.image && (
          <button onClick={still.retake} disabled={still.busy}>
            Ambil ulang gambar
          </button>
        )}
      </div>
      <div className="zone-page">
        <div className="zone-picture">
          {still.error && (
            <div className="notice notice-error" role="status">
              <p>Gambar kamera tidak bisa diambil. {still.error}.</p>
              {!still.image && (
                <>
                  <p>Zona baru belum bisa digambar, tetapi nama zona yang ada tetap bisa diubah.</p>
                  <button onClick={still.retake}>Coba lagi</button>
                </>
              )}
            </div>
          )}
          {!still.image && still.busy && <p className="empty">Mengambil gambar kamera…</p>}
          {still.image && (
            <>
              <ZoneEditor
                image={still.image}
                zones={zones?.filter(({ id }) => id !== editing?.id) ?? []}
                draft={editing?.draft ?? null}
                onChange={change}
              />
              <p role="status">{instruction(editing?.draft ?? null)}</p>
            </>
          )}
        </div>
        {editing ? (
          <ZoneForm
            key={editing.id ?? 'baru'}
            editing={editing}
            canDraw={still.image !== null}
            saving={saving}
            onName={(name) => setEditing({ ...editing, name })}
            onSettings={(settings) => setEditing({ ...editing, settings })}
            onDraft={change}
            onCancel={cancel}
            onSave={() => save(editing)}
          />
        ) : (
          <section className="zone-side" aria-label="Zona di kamera ini">
            <h2>Tambah zona</h2>
            <div className="actions">
              {KINDS.map((kind) => (
                <button key={kind} disabled={!still.image || !zones} onClick={() => start(kind)}>
                  {KIND_LABEL[kind]}
                </button>
              ))}
            </div>
            {error && (
              <div className="notice notice-error">
                <p>Daftar zona tidak bisa dimuat. {error}.</p>
                <button onClick={reload}>Muat ulang zona</button>
              </div>
            )}
            {zones?.length === 0 && <p className="muted">Belum ada zona di kamera ini.</p>}
            <ul className="rows">
              {zones?.map((zone) => (
                <li key={zone.id}>
                  <div>
                    <strong>{zone.name}</strong>
                    <div className="muted">{KIND_LABEL[zone.kind]}</div>
                  </div>
                  <div className="actions">
                    <button
                      aria-label={`Ubah ${zone.name}`}
                      onClick={() => {
                        const { id, name, kind, points } = zone
                        setEditing({ id, name, draft: { kind, points, closed: true }, settings: settingsOf(zone) })
                      }}
                    >
                      Ubah
                    </button>
                    <button className="danger" aria-label={`Hapus ${zone.name}`} onClick={() => setDeleting(zone)}>
                      Hapus
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>
      {deleting && (
        <DialogForm
          title="Hapus zona"
          submitLabel="Hapus zona"
          danger
          onClose={() => setDeleting(null)}
          onSubmit={async () => {
            await api('DELETE', `/zones/${deleting.id}`)
            update((all) => all.filter(({ id }) => id !== deleting.id))
          }}
        >
          <p>
            Zona “{deleting.name}” akan dihapus dan tidak bisa dikembalikan.
            {deleting.kind === 'work_area' ? ' Riwayat statusnya' : ' Riwayat kunjungannya'} ikut terhapus. Riwayat alert tetap ada.
          </p>
        </DialogForm>
      )}
    </>
  )
}

function instruction(draft: Draft | null): string {
  if (!draft) return 'Pilih jenis zona untuk mulai menggambar.'
  if (draft.closed) return 'Geser titiknya untuk merapikan, lalu simpan.'
  if (draft.kind === 'door') return 'Klik kedua ujung pintu.'
  return 'Klik tiap sudut area. Klik titik pertama atau “Selesai” untuk menutupnya.'
}

type FormProps = {
  editing: Editing
  canDraw: boolean
  saving: boolean
  onName: (name: string) => void
  onSettings: (settings: Settings) => void
  onDraft: (update: (draft: Draft) => Draft) => void
  onCancel: () => void
  onSave: () => Promise<void>
}

function ZoneForm({ editing, canDraw, saving, onName, onSettings, onDraft, onCancel, onSave }: FormProps) {
  const { id, name, draft, settings } = editing
  const form = useSubmit(onSave)
  const label = KIND_LABEL[draft.kind]
  return (
    <form className="zone-side panel" onSubmit={form.onSubmit}>
      <h2>{id === null ? `${label} baru` : `Ubah ${label.toLowerCase()}`}</h2>
      {form.error && (
        <p className="notice notice-error" role="alert">
          {form.error}
        </p>
      )}
      {draft.kind === 'work_area' && (
        <p className="muted">Gambar di area yang hanya dilalui pegawai, misalnya di belakang meja kasir.</p>
      )}
      {draft.kind === 'door' && <p className="muted">Panah menunjuk ke arah masuk.</p>}
      <fieldset disabled={saving}>
        <FormField label="Nama" value={name} onChange={onName} maxLength={100} autoComplete="off" required />
        {draft.kind === 'work_area' && <WorkAreaFields settings={settings} onChange={onSettings} />}
        {draft.kind === 'queue' && (
          <FormField
            label="Beri tahu mulai (orang)"
            type="number"
            min={2}
            max={50}
            hint="Alert muncul setelah sebanyak ini mengantre bersama selama 30 detik"
            value={settings.queueLimit}
            onChange={(queueLimit) => onSettings({ ...settings, queueLimit })}
            required
          />
        )}
        {canDraw && (
          <div className="actions">
            {draft.kind !== 'door' && !draft.closed && (
              <button type="button" disabled={!canFinish(draft)} onClick={() => onDraft(finish)}>
                Selesai
              </button>
            )}
            {!draft.closed && (
              <button type="button" disabled={draft.points.length === 0} onClick={() => onDraft(undo)}>
                Hapus titik terakhir
              </button>
            )}
            {draft.kind !== 'door' && draft.closed && (
              <button type="button" onClick={() => onDraft(undo)}>
                Buka lagi
              </button>
            )}
            {draft.kind === 'door' && draft.closed && (
              <button type="button" onClick={() => onDraft(flip)}>
                Balik arah
              </button>
            )}
            {draft.closed && (
              <button type="button" onClick={() => onDraft((current) => ({ ...current, points: [], closed: false }))}>
                Gambar ulang
              </button>
            )}
          </div>
        )}
        <div className="actions">
          <button type="button" onClick={onCancel}>
            Batal
          </button>
          <button className="primary" disabled={!draft.closed}>
            Simpan
          </button>
        </div>
      </fieldset>
    </form>
  )
}

function WorkAreaFields({ settings, onChange }: { settings: Settings; onChange: (settings: Settings) => void }) {
  const set = (key: keyof Settings) => (value: string) => onChange({ ...settings, [key]: value })
  return (
    <>
      <FormField
        label="Beri tahu setelah kosong (menit)"
        type="number"
        min={1}
        max={120}
        value={settings.alertMinutes}
        onChange={set('alertMinutes')}
        required
      />
      <FormField
        label="Waktu tunggu (detik)"
        type="number"
        min={5}
        max={60}
        hint="Area baru dianggap kosong setelah tidak ada orang selama ini"
        value={settings.waitSeconds}
        onChange={set('waitSeconds')}
        required
      />
      <div className="field" role="group" aria-label="Jam kerja">
        <span>Jam kerja</span>
        <label className="check">
          <input
            type="checkbox"
            checked={settings.followStore}
            onChange={(event) => onChange({ ...settings, followStore: event.target.checked })}
          />
          Ikuti jam buka toko
        </label>
        {!settings.followStore && (
          <div className="hours">
            <FormField label="Jam mulai" type="time" value={settings.starts} onChange={set('starts')} required />
            <FormField label="Jam selesai" type="time" value={settings.ends} onChange={set('ends')} required />
          </div>
        )}
      </div>
    </>
  )
}
