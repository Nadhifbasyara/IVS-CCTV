import { useState } from 'react'
import { api } from '../api/client'
import type { Store } from '../api/types'
import { DialogForm } from '../components/DialogForm'
import { FormField } from '../components/FormField'
import { useTitle } from '../components/useTitle'
import { useSession } from '../session/session'

type Open = { kind: 'add' } | { kind: 'edit' | 'toggle'; store: Store }

const TIMEZONES = { 'Asia/Jakarta': 'WIB', 'Asia/Makassar': 'WITA', 'Asia/Jayapura': 'WIT' }

const hour = (time: string) => time.slice(0, 5).replace(':', '.')

export function StoresPage() {
  const { stores, reloadStores } = useSession()
  const [open, setOpen] = useState<Open | null>(null)
  useTitle('Semua toko · IVS Restoran dan Kafe')
  const close = () => setOpen(null)
  const addButton = (
    <button className="primary" onClick={() => setOpen({ kind: 'add' })}>
      Tambah toko
    </button>
  )

  return (
    <>
      <div className="page-title">
        <h1>Semua toko</h1>
        {stores.length > 0 && addButton}
      </div>
      {stores.length === 0 && (
        <div className="empty">
          <p>Belum ada toko.</p>
          {addButton}
        </div>
      )}
      <ul className="rows">
        {stores.map((store) => (
          <li key={store.id}>
            <div>
              <strong>{store.name}</strong>
              <div className="muted">{store.address || 'Alamat belum diisi'}</div>
              <div className="muted">
                {store.opens_at && store.closes_at
                  ? `Buka ${hour(store.opens_at)}–${hour(store.closes_at)}`
                  : 'Jam buka belum diisi'}
              </div>
            </div>
            <span className="status">{store.active ? 'Aktif' : 'Nonaktif'}</span>
            <div className="actions">
              <button aria-label={`Ubah ${store.name}`} onClick={() => setOpen({ kind: 'edit', store })}>
                Ubah
              </button>
              <button
                className={store.active ? 'danger' : undefined}
                aria-label={`${store.active ? 'Nonaktifkan' : 'Aktifkan'} ${store.name}`}
                onClick={() => setOpen({ kind: 'toggle', store })}
              >
                {store.active ? 'Nonaktifkan' : 'Aktifkan'}
              </button>
            </div>
          </li>
        ))}
      </ul>
      {open?.kind === 'add' && <StoreForm onClose={close} onSaved={reloadStores} />}
      {open?.kind === 'edit' && <StoreForm store={open.store} onClose={close} onSaved={reloadStores} />}
      {open?.kind === 'toggle' && (
        <DialogForm
          title={open.store.active ? 'Nonaktifkan toko' : 'Aktifkan toko'}
          submitLabel={open.store.active ? 'Nonaktifkan' : 'Aktifkan'}
          danger={open.store.active}
          onClose={close}
          onSubmit={async () => {
            await api('PATCH', `/stores/${open.store.id}`, { active: !open.store.active })
            await reloadStores()
          }}
        >
          <p>
            {open.store.active
              ? `Kamera ${open.store.name} berhenti dan semua penggunanya langsung keluar.`
              : `Kamera ${open.store.name} berjalan lagi dan penggunanya bisa masuk.`}
          </p>
        </DialogForm>
      )}
    </>
  )
}

type FormProps = { store?: Store; onClose: () => void; onSaved: () => Promise<void> }

function StoreForm({ store, onClose, onSaved }: FormProps) {
  const [name, setName] = useState(store?.name ?? '')
  const [address, setAddress] = useState(store?.address ?? '')
  const [opensAt, setOpensAt] = useState(store?.opens_at?.slice(0, 5) ?? '')
  const [closesAt, setClosesAt] = useState(store?.closes_at?.slice(0, 5) ?? '')
  const [timezone, setTimezone] = useState(store?.timezone ?? 'Asia/Jakarta')

  const save = async () => {
    const body = { name, address, opens_at: opensAt || null, closes_at: closesAt || null, timezone }
    await (store ? api('PATCH', `/stores/${store.id}`, body) : api('POST', '/stores', body))
    await onSaved()
  }
  return (
    <DialogForm title={store ? 'Ubah toko' : 'Tambah toko'} onClose={onClose} onSubmit={save}>
      <FormField label="Nama" value={name} onChange={setName} maxLength={100} required />
      <FormField label="Alamat" value={address} onChange={setAddress} />
      <FormField label="Jam buka" type="time" value={opensAt} onChange={setOpensAt} />
      <FormField label="Jam tutup" type="time" value={closesAt} onChange={setClosesAt} />
      <div className="field">
        <label htmlFor="timezone">Zona waktu</label>
        <select id="timezone" value={timezone} onChange={(event) => setTimezone(event.target.value)}>
          {Object.entries(TIMEZONES).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </div>
    </DialogForm>
  )
}
