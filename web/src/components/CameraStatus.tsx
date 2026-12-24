import type { Camera } from '../api/types'

const TEXT = { online: 'Tersambung', offline: 'Terputus', unknown: 'Belum diketahui' }

export function CameraStatus({ camera }: { camera: Camera }) {
  if (!camera.enabled) return <span className="status">Nonaktif</span>
  return <span className={`status status-${camera.status}`}>{TEXT[camera.status]}</span>
}
