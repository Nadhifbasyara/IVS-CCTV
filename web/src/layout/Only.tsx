import type { ReactNode } from 'react'
import type { Role } from '../api/types'
import { useSession } from '../session/session'

/** Hanya untuk kenyamanan. Hak akses yang sebenarnya diperiksa server. */
export function Only({ roles, children }: { roles: Role[]; children: ReactNode }) {
  const { user } = useSession()
  return roles.includes(user.role) ? children : <p>Halaman ini tidak tersedia untuk akun Anda.</p>
}
