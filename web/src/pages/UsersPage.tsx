import { useState } from 'react'
import { api } from '../api/client'
import type { User } from '../api/types'
import { useApi } from '../api/useApi'
import { DialogForm } from '../components/DialogForm'
import { FormField } from '../components/FormField'
import { useTitle } from '../components/useTitle'
import { useSession } from '../session/session'
import { ROLE_NAMES } from './roles'

type Open = { kind: 'add' } | { kind: 'rename' | 'password' | 'deactivate'; user: User }

export function UsersPage() {
  const { store, user: me } = useSession()
  const { data: users, error, reload } = useApi<User[]>(store && `/stores/${store.id}/users`)
  const [open, setOpen] = useState<Open | null>(null)
  useTitle(store && `Pengguna · ${store.name}`)
  const [activating, setActivating] = useState<User | null>(null)

  if (!store) return <p>Belum ada toko. Tambahkan toko lebih dulu.</p>
  const close = () => setOpen(null)
  const change = async (user: User, changes: Partial<User>) => {
    await api('PATCH', `/users/${user.id}`, changes)
    await reload()
  }
  const addButton = (
    <button className="primary" onClick={() => setOpen({ kind: 'add' })}>
      Tambah pengguna
    </button>
  )

  return (
    <>
      <div className="page-title">
        <h1>Pengguna {store.name}</h1>
        {users && users.length > 0 && addButton}
      </div>
      {error && <p className="notice notice-error">{error}</p>}
      {!users && !error && <p>Memuat pengguna…</p>}
      {users?.length === 0 && (
        <div className="empty">
          <p>Belum ada pengguna di toko ini.</p>
          {addButton}
        </div>
      )}
      <ul className="rows">
        {users?.map((user) => (
          <li key={user.id}>
            <div>
              <strong>{user.name}</strong>
              <div className="muted">
                {user.username}, {ROLE_NAMES[user.role]}
              </div>
            </div>
            <span className="status">{user.active ? 'Aktif' : 'Nonaktif'}</span>
            {/* Admin hanya mengelola pegawai. Aturan ini juga diperiksa server. */}
            {(me.role === 'superadmin' || user.role === 'employee') && (
              <div className="actions">
                <button aria-label={`Ubah nama ${user.name}`} onClick={() => setOpen({ kind: 'rename', user })}>
                  Ubah nama
                </button>
                <button aria-label={`Ganti sandi ${user.name}`} onClick={() => setOpen({ kind: 'password', user })}>
                  Ganti sandi
                </button>
                {user.active ? (
                  <button
                    className="danger"
                    aria-label={`Nonaktifkan ${user.name}`}
                    onClick={() => setOpen({ kind: 'deactivate', user })}
                  >
                    Nonaktifkan
                  </button>
                ) : (
                  <button aria-label={`Aktifkan ${user.name}`} onClick={() => setActivating(user)}>
                    Aktifkan
                  </button>
                )}
              </div>
            )}
          </li>
        ))}
      </ul>
      {open?.kind === 'add' && (
        <AddUser storeId={store.id} canAddAdmin={me.role === 'superadmin'} onClose={close} onSaved={reload} />
      )}
      {open?.kind === 'rename' && (
        <RenameUser user={open.user} onClose={close} onSave={(name) => change(open.user, { name })} />
      )}
      {open?.kind === 'password' && <ResetPassword user={open.user} onClose={close} />}
      {open?.kind === 'deactivate' && (
        <DialogForm
          title="Nonaktifkan pengguna"
          submitLabel="Nonaktifkan"
          danger
          onClose={close}
          onSubmit={() => change(open.user, { active: false })}
        >
          <p>{open.user.name} langsung keluar dari semua perangkat dan tidak bisa masuk lagi.</p>
        </DialogForm>
      )}
      {activating && (
        <DialogForm
          title="Aktifkan pengguna"
          submitLabel="Aktifkan"
          onClose={() => setActivating(null)}
          onSubmit={() => change(activating, { active: true })}
        >
          <p>{activating.name} bisa masuk lagi dengan kata sandi yang lama.</p>
        </DialogForm>
      )}
    </>
  )
}

type AddProps = { storeId: number; canAddAdmin: boolean; onClose: () => void; onSaved: () => Promise<void> }

function AddUser({ storeId, canAddAdmin, onClose, onSaved }: AddProps) {
  const [name, setName] = useState('')
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [role, setRole] = useState('employee')

  const save = async () => {
    await api('POST', `/stores/${storeId}/users`, { name, username, password, role })
    await onSaved()
  }
  return (
    <DialogForm title="Tambah pengguna" onClose={onClose} onSubmit={save}>
      <FormField label="Nama" value={name} onChange={setName} maxLength={100} required />
      <FormField
        label="Username"
        value={username}
        onChange={setUsername}
        autoComplete="off"
        autoCapitalize="none"
        required
      />
      <FormField
        label="Kata sandi"
        type="password"
        hint="Minimal 8 karakter"
        value={password}
        onChange={setPassword}
        autoComplete="new-password"
        required
      />
      {canAddAdmin && (
        <div className="field">
          <label htmlFor="role">Peran</label>
          <select id="role" value={role} onChange={(event) => setRole(event.target.value)}>
            <option value="employee">{ROLE_NAMES.employee}</option>
            <option value="admin">{ROLE_NAMES.admin}</option>
          </select>
        </div>
      )}
    </DialogForm>
  )
}

type RenameProps = { user: User; onClose: () => void; onSave: (name: string) => Promise<void> }

function RenameUser({ user, onClose, onSave }: RenameProps) {
  const [name, setName] = useState(user.name)
  return (
    <DialogForm title="Ubah nama" onClose={onClose} onSubmit={() => onSave(name)}>
      <FormField label="Nama" value={name} onChange={setName} maxLength={100} required />
    </DialogForm>
  )
}

function ResetPassword({ user, onClose }: { user: User; onClose: () => void }) {
  const [password, setPassword] = useState('')
  return (
    <DialogForm
      title={`Ganti sandi ${user.name}`}
      onClose={onClose}
      onSubmit={() => api('POST', `/users/${user.id}/password`, { new: password })}
    >
      <FormField
        label="Kata sandi baru"
        type="password"
        hint={`Minimal 8 karakter. ${user.name} perlu masuk lagi di semua perangkat.`}
        value={password}
        onChange={setPassword}
        autoComplete="new-password"
        required
      />
    </DialogForm>
  )
}
