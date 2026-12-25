import { Bell, BriefcaseBusiness, Cctv, CircleUserRound, Footprints, LayoutDashboard, LogOut, Menu as MenuIcon, MonitorPlay, Store, Users, type LucideIcon } from 'lucide-react'
import { useRef, useState, type KeyboardEvent } from 'react'
import { Navigate, NavLink, Outlet, useLocation, useNavigate } from 'react-router'
import { AlertBar } from '../alerts/AlertBar'
import { clock } from '../alerts/text'
import { errorMessage } from '../api/client'
import type { Alert, Analytics, Role } from '../api/types'
import { useApi } from '../api/useApi'
import { useSession, useSessionState } from '../session/session'

const STATUS_REFRESH_MS = 10_000
const ALERTS_REFRESH_MS = 5_000
const NO_ALERTS: Alert[] = []

export type LayoutContext = {
  /** Null jika status analitik belum atau tidak bisa diketahui. */
  analytics: Analytics | null
  /** Alert yang masih terbuka di toko ini. */
  alerts: Alert[]
  /** Salah selama daftar alert belum pernah berhasil dimuat, jadi kosong belum tentu aman. */
  alertsLoaded: boolean
  unread: number
  reloadUnread: () => Promise<void>
  /** Waktu alert terakhir diambil, untuk menghitung lamanya. */
  now: Date
}

type Item = { to: string; label: string; icon: LucideIcon; roles: Role[] }

const ALL: Role[] = ['superadmin', 'admin', 'employee']
const MENU: Item[] = [
  { to: '/ringkasan', label: 'Ringkasan', icon: LayoutDashboard, roles: ALL },
  { to: '/live', label: 'Live', icon: MonitorPlay, roles: ALL },
  { to: '/alert', label: 'Alert', icon: Bell, roles: ALL },
  { to: '/pelanggan', label: 'Pelanggan', icon: Footprints, roles: ['superadmin', 'admin'] },
  { to: '/pegawai', label: 'Pegawai', icon: BriefcaseBusiness, roles: ['superadmin', 'admin'] },
  { to: '/pengaturan/kamera', label: 'Kamera', icon: Cctv, roles: ['superadmin', 'admin'] },
  { to: '/pengaturan/pengguna', label: 'Pengguna', icon: Users, roles: ['superadmin', 'admin'] },
  { to: '/toko', label: 'Semua toko', icon: Store, roles: ['superadmin'] },
  { to: '/akun', label: 'Akun', icon: CircleUserRound, roles: ALL },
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
  const alertsPath = store && `/stores/${store.id}/alerts`
  const { data: openAlerts, updatedAt, error: alertsError } = useApi<Alert[]>(alertsPath && `${alertsPath}?open=true`, ALERTS_REFRESH_MS)
  const { data: unreadCount, reload: reloadUnread } = useApi<{ count: number }>(
    alertsPath && `${alertsPath}/unread`,
    ALERTS_REFRESH_MS,
  )
  const [openedAt] = useState(() => new Date())
  const alerts = openAlerts ?? NO_ALERTS
  const unread = unreadCount?.count ?? 0
  const now = updatedAt ?? openedAt
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const menuButton = useRef<HTMLButtonElement>(null)
  const [logoutError, setLogoutError] = useState<string | null>(null)
  const activeStores = stores.filter((item) => item.active)
  const analytics = status?.analytics ?? null

  const changeStore = (id: number) => {
    setStoreId(id)
    // Kamera yang sedang dibuka milik toko sebelumnya.
    if (pathname.startsWith('/live/')) navigate('/live')
  }
  const closeOnEscape = ({ key }: KeyboardEvent) => {
    if (key !== 'Escape' || !open) return
    setOpen(false)
    menuButton.current?.focus()
  }
  const leave = () => {
    setLogoutError(null)
    logout().catch((error) => setLogoutError(`Belum keluar. ${errorMessage(error)}`))
  }

  return (
    <div className="app" onKeyDown={closeOnEscape}>
      <a className="skip" href="#isi">
        Langsung ke isi
      </a>
      <header className="topbar">
        <button
          ref={menuButton}
          className="menu-button"
          aria-expanded={open}
          aria-controls="menu"
          onClick={() => setOpen(!open)}
        >
          <MenuIcon size={18} aria-hidden /> Menu
        </button>
        {user.role === 'superadmin' && activeStores.length > 0 ? (
          <select
            className="store-picker"
            aria-label="Toko"
            value={store?.id}
            onChange={(event) => changeStore(Number(event.target.value))}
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
        {analytics === 'sample' && <span className="badge badge-sample">Data contoh</span>}
        {analytics === 'stopped' && <span className="badge badge-stopped">Deteksi berhenti</span>}
      </header>
      {open && <div className="menu-backdrop" onClick={() => setOpen(false)} />}
      <div id="menu" className={open ? 'sidebar open' : 'sidebar'}>
        <p className="brand">
          <img src="/favicon.svg" alt="" width={32} height={32} />
          IVS Restoran dan Kafe
        </p>
        <nav aria-label="Menu utama">
          {MENU.filter((item) => item.roles.includes(user.role)).map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to} onClick={() => setOpen(false)}>
              <Icon size={18} aria-hidden /> {label}
              {to === '/alert' && unread > 0 && (
                <span className="unread">
                  {unread > 99 ? '99+' : unread}
                  <span className="visually-hidden"> belum dibaca</span>
                </span>
              )}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-user">
          <span className="muted">{user.name}</span>
          <button onClick={leave}>
            <LogOut size={18} aria-hidden /> Keluar
          </button>
        </div>
      </div>
      <main id="isi" className="page" tabIndex={-1}>
        {logoutError && (
          <p className="notice notice-error" role="alert">
            {logoutError}
          </p>
        )}
        {store && alertsError && (
          <p className="notice notice-error alerts-stale" role="status">
            {updatedAt
              ? `Alert tidak bisa diperbarui sejak ${clock(updatedAt.toISOString(), store.timezone)}.`
              : 'Alert tidak bisa dimuat.'}
          </p>
        )}
        {store && openAlerts && (
          <AlertBar key={store.id} open={alerts} now={now} timezone={store.timezone} listed={pathname !== '/ringkasan'} />
        )}
        <Outlet context={{ analytics, alerts, alertsLoaded: openAlerts !== null, unread, reloadUnread, now } satisfies LayoutContext} />
      </main>
    </div>
  )
}
