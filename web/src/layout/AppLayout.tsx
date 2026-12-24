import { useState } from 'react'
import { Navigate, NavLink, Outlet, useLocation } from 'react-router'
import { errorMessage } from '../api/client'
import { useApi } from '../api/useApi'
import type { Analytics, Role } from '../api/types'
import { useSession, useSessionState } from '../session/session'

const STATUS_REFRESH_MS = 10_000

type Item = { to: string; label: string; roles: Role[] }

const ALL: Role[] = ['superadmin', 'admin', 'employee']
const MENU: Item[] = [
  { to: '/live', label: 'Live', roles: ALL },
  { to: '/pengaturan/kamera', label: 'Kamera', roles: ['superadmin', 'admin'] },
  { to: '/pengaturan/pengguna', label: 'Pengguna', roles: ['superadmin', 'admin'] },
  { to: '/toko', label: 'Semua toko', roles: ['superadmin'] },
  { to: '/akun', label: 'Akun', roles: ALL },
]

export function AppLayout() {
  const { status, session } = useSessionState()
  const location = useLocation()

  if (status === 'loading') return <p className="page">Memuat…</p>
  if (status === 'error') return <p className="page">Tidak bisa terhubung ke server. Muat ulang halaman ini.</p>
  if (!session) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  return <SignedIn />
}

function SignedIn() {
  const { user, store, stores, setStoreId, logout } = useSession()
  const { data: status } = useApi<{ analytics: Analytics }>('/status', STATUS_REFRESH_MS)
  const [open, setOpen] = useState(false)
  const [logoutError, setLogoutError] = useState<string | null>(null)

  const leave = () => {
    setLogoutError(null)
    logout().catch((error) => setLogoutError(`Belum keluar. ${errorMessage(error)}`))
  }
  const activeStores = stores.filter((item) => item.active)

  return (
    <>
      <header className="topbar">
        <button className="menu-button" aria-expanded={open} onClick={() => setOpen(!open)}>
          Menu
        </button>
        {user.role === 'superadmin' && activeStores.length > 0 ? (
          <select
            className="store-picker"
            aria-label="Toko"
            value={store?.id}
            onChange={(event) => setStoreId(Number(event.target.value))}
          >
            {activeStores.map(({ id, name }) => (
              <option key={id} value={id}>
                {name}
              </option>
            ))}
          </select>
        ) : (
          <strong className="store-name">{store?.name}</strong>
        )}
        {status?.analytics === 'sample' && <span className="badge badge-sample">Data contoh</span>}
        {status?.analytics === 'stopped' && <span className="badge badge-stopped">Analitik berhenti</span>}
        <nav className={open ? 'menu open' : 'menu'} aria-label="Menu utama">
          {MENU.filter((item) => item.roles.includes(user.role)).map(({ to, label }) => (
            <NavLink key={to} to={to} onClick={() => setOpen(false)}>
              {label}
            </NavLink>
          ))}
          <span className="menu-user muted">{user.name}</span>
          <button onClick={leave}>Keluar</button>
        </nav>
      </header>
      <main className="page">
        {logoutError && (
          <p className="notice notice-error" role="alert">
            {logoutError}
          </p>
        )}
        <Outlet />
      </main>
    </>
  )
}
