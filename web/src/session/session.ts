import { createContext, useContext } from 'react'
import type { Me, Store } from '../api/types'

export type Session = {
  user: Me
  /** Toko yang sedang ditampilkan. Null jika superadmin belum punya toko. */
  store: { id: number; name: string } | null
  /** Hanya terisi untuk superadmin. */
  stores: Store[]
  setStoreId: (id: number) => void
  reloadStores: () => Promise<void>
  logout: () => Promise<void>
}

export type SessionState = {
  status: 'loading' | 'out' | 'in' | 'error'
  expired: boolean
  session: Session | null
  login: (username: string, password: string) => Promise<void>
}

export const SessionContext = createContext<SessionState | null>(null)

export function useSessionState(): SessionState {
  const state = useContext(SessionContext)
  if (!state) throw new Error('SessionProvider belum dipasang')
  return state
}

/** Untuk halaman yang hanya tampil setelah masuk. */
export function useSession(): Session {
  const { session } = useSessionState()
  if (!session) throw new Error('Belum masuk')
  return session
}
