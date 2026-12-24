import type { Camera } from '../api/types'
import { cameraHealth, type PlayerStatus } from '../live/health'

export function CameraStatus({ camera, player }: { camera: Camera; player?: PlayerStatus }) {
  if (!camera.enabled) return <span className="status">Nonaktif</span>
  const { tone, text } = cameraHealth(camera, player)
  return <span className={`status status-${tone}`}>{text}</span>
}
