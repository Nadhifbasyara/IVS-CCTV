export type Role = 'superadmin' | 'admin' | 'employee'

export type Me = {
  id: number
  name: string
  username: string
  role: Role
  store: { id: number; name: string } | null
}

export type Store = {
  id: number
  name: string
  address: string
  opens_at: string | null
  closes_at: string | null
  timezone: string
  active: boolean
}

export type User = { id: number; name: string; username: string; role: Role; active: boolean }

export type Camera = {
  id: number
  name: string
  host: string
  enabled: boolean
  status: 'online' | 'offline' | 'unknown'
}

export type Analytics = 'live' | 'sample' | 'stopped'
