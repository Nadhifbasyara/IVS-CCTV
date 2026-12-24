import type { Camera } from '../api/types'
import { cameraHealth, type PlayerStatus } from '../live/health'

/** `quiet`: selama kamera baik, statusnya hanya dibacakan pembaca layar. */
export function CameraStatus({ camera, player, quiet }: { camera: Camera; player?: PlayerStatus; quiet?: boolean }) {
  if (!camera.enabled) return <span className="status">Nonaktif</span>
  const { tone, text } = cameraHealth(camera, player)
  return <span className={quiet && tone === 'online' ? 'visually-hidden' : `status status-${tone}`}>{text}</span>
}
