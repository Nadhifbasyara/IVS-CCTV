export type Role = 'superadmin' | 'admin' | 'employee'

export type Me = {
  id: number
  name: string
  username: string
  role: Role
  store: StoreInfo | null
}

export type StoreInfo = {
  id: number
  name: string
  opens_at: string | null
  closes_at: string | null
  timezone: string
}

export type Store = StoreInfo & { address: string; active: boolean }

export type User = { id: number; name: string; username: string; role: Role; active: boolean }

export type Camera = {
  id: number
  name: string
  host: string
  enabled: boolean
  status: 'online' | 'offline' | 'unknown'
}

export type Analytics = 'live' | 'sample' | 'stopped'

/** Titik [x, y] bernilai 0-1 terhadap gambar video. */
export type Point = [number, number]

export type ZoneKind = 'door' | 'table' | 'queue' | 'work_area'

export type Zone = { id: number; camera_id: number; name: string; kind: ZoneKind; points: Point[] }
