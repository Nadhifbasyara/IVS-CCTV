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

export type AnalyticsModule = 'pelanggan' | 'pegawai'

export type Camera = {
  id: number
  name: string
  host: string
  enabled: boolean
  status: 'online' | 'offline' | 'unknown'
  modules: AnalyticsModule[]
}

export type Analytics = 'live' | 'sample' | 'stopped'

/** Titik [x, y] bernilai 0-1 terhadap gambar video. */
export type Point = [number, number]

export type ZoneKind = 'door' | 'table' | 'queue' | 'work_area'

export type Zone = {
  id: number
  camera_id: number
  name: string
  kind: ZoneKind
  points: Point[]
  /** Empat isian ini hanya berlaku untuk area kerja. Tanpa jam, mengikuti jam buka toko. */
  alert_after_minutes: number
  empty_after_seconds: number
  starts_at: string | null
  ends_at: string | null
  /** Hanya berlaku untuk antrean. */
  queue_limit: number
}

export type WorkArea = {
  zone_id: number
  camera_id: number
  name: string
  status: 'occupied' | 'empty' | 'unknown'
  since: string | null
  on_duty: boolean
}

export type Alert = {
  id: number
  kind: 'area_empty' | 'camera_offline' | 'queue_long'
  /** Nama zona atau kamera saat alert dibuat. */
  subject: string
  camera_id: number | null
  sample: boolean
  /** Jumlah orang saat alert antrean muncul. */
  people: number | null
  started_at: string
  opened_at: string
  ended_at: string | null
  end_reason: 'filled' | 'unknown' | 'off_duty' | 'online' | 'removed' | 'normal' | null
  read_at: string | null
  telegram_failed: boolean
}

export type AreaPeriod = { status: 'occupied' | 'empty'; started_at: string; ended_at: string }

export type AreaHistory = {
  zone_id: number
  name: string
  duty: { starts_at: string; ends_at: string }
  /** Sudah dipotong ke jam kerja. Celahnya berarti tidak diketahui. */
  periods: AreaPeriod[]
  occupied_seconds: number
  empty_seconds: number
}

export type WorkAreaHistory = { starts_at: string; ends_at: string; areas: AreaHistory[]; sample: boolean }

export type TelegramStatus = { available: boolean; linked: boolean; enabled: boolean }

/** Null berarti jam itu tidak teramati, bukan nol. */
export type Hour = { starts_at: string; visitors: number | null; returning: number | null }

export type Summary = {
  day: string
  visitors: number | null
  tables: { occupied: number; total: number; unknown: number }
  queue: { people: number | null; zones: number; unknown: number }
  areas: { empty: number; total: number; unknown: number }
  hours: Hour[]
  sample: boolean
  /** Jenis zona yang belum digambar di toko ini. */
  missing: ZoneKind[]
}

type DayRow = { zone_id: number; name: string; observed: boolean; median_seconds: number | null; incomplete: number }

export type Customers = {
  starts_at: string
  ends_at: string
  hours: Hour[]
  out: number | null
  tables: (DayRow & { visits: number; occupied_seconds: number })[]
  queues: (DayRow & { people: number; max_seconds: number | null })[]
  sample: boolean
}

export type HeatmapData = { columns: number; rows: number; seconds: number[]; observed_seconds: number; sample: boolean }
