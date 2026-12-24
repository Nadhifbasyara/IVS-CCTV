import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, ApiError, setSessionExpiredHandler } from '../api/client'
import type { Me, Store } from '../api/types'
import { SessionContext, type SessionState } from './session'

const STORE_KEY = 'ivs.storeId'

export function SessionProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<SessionState['status']>('loading')
  const [expired, setExpired] = useState(false)
  const [user, setUser] = useState<Me | null>(null)
  const [stores, setStores] = useState<Store[]>([])
  const [storeId, setStoreIdState] = useState(() => Number(localStorage.getItem(STORE_KEY)))

  const enter = useCallback(async (me: Me) => {
    setStores(me.role === 'superadmin' ? await api<Store[]>('GET', '/stores') : [])
    setUser(me)
    setExpired(false)
    setStatus('in')
  }, [])

  const leave = useCallback((wasExpired: boolean) => {
    setUser(null)
    setExpired(wasExpired)
    setStatus('out')
  }, [])

  useEffect(() => {
    api<Me>('GET', '/me')
      .then(enter)
      .catch((error) => setStatus(error instanceof ApiError && error.status === 401 ? 'out' : 'error'))
  }, [enter])

  useEffect(() => {
    if (status !== 'in') return
    setSessionExpiredHandler(() => leave(true))
    return () => setSessionExpiredHandler(null)
  }, [status, leave])

  const state = useMemo<SessionState>(() => {
    const active = stores.filter((store) => store.active)
    const chosen = active.find((store) => store.id === storeId) ?? active[0] ?? null
    return {
      status,
      expired,
      login: async (username, password) => enter(await api<Me>('POST', '/login', { username, password })),
      session: user && {
        user,
        stores,
        store: user.role === 'superadmin' ? chosen : user.store,
        setStoreId: (id) => {
          localStorage.setItem(STORE_KEY, String(id))
          setStoreIdState(id)
        },
        reloadStores: async () => setStores(await api<Store[]>('GET', '/stores')),
        logout: async () => {
          setSessionExpiredHandler(null)
          await api('POST', '/logout').catch((error) => {
            if (!(error instanceof ApiError && error.status === 401)) throw error
          })
          leave(false)
        },
      },
    }
  }, [status, expired, user, stores, storeId, enter, leave])

  return <SessionContext value={state}>{children}</SessionContext>
}
