import { useEffect, useRef, useState, type PointerEvent } from 'react'
import { duration } from '../alerts/text'
import type { Camera, HeatmapData } from '../api/types'
import { useApi } from '../api/useApi'
import { captureFrame } from '../live/still'
import { busiest, heatColors } from './heat'

const REFRESH_MS = 60_000

type Props = { storeId: number; day: string }

export function HeatmapSection({ storeId, day }: Props) {
  const { data: cameras, error } = useApi<Camera[]>(`/stores/${storeId}/cameras`)
  const [chosen, setChosen] = useState<number | null>(null)
  const camera = cameras?.find(({ id }) => id === chosen) ?? cameras?.[0]

  return (
    <section aria-label="Heatmap" className="customer-section">
      <div className="heat-head">
        <h2>Heatmap</h2>
        {cameras && cameras.length > 0 && (
          <select aria-label="Kamera" value={camera?.id} onChange={(event) => setChosen(Number(event.target.value))}>
            {cameras.map(({ id, name }) => (
              <option key={id} value={id}>
                {name}
              </option>
            ))}
          </select>
        )}
      </div>
      {error && !cameras && <p className="notice notice-error">Daftar kamera tidak bisa dimuat. {error}.</p>}
      {cameras?.length === 0 && <p className="muted">Belum ada kamera di toko ini.</p>}
      {camera && <CameraHeat key={`${camera.id}-${day}`} camera={camera} day={day} />}
    </section>
  )
}

function CameraHeat({ camera, day }: { camera: Camera; day: string }) {
  const { data, error } = useApi<HeatmapData>(`/cameras/${camera.id}/heatmap?day=${day}`, REFRESH_MS)
  if (!data) return <p>{error ? `Heatmap tidak bisa dimuat. ${error}.` : 'Memuat heatmap…'}</p>
  if (data.observed_seconds === 0) return <p className="muted">Kamera ini tidak diamati pada hari itu.</p>
  return <HeatPicture camera={camera} data={data} />
}

/** Gambar kamera sekarang, sebagai latar. `failed` jika tidak bisa diambil. */
function useBackground(cameraId: number) {
  const [state, setState] = useState<{ image: HTMLCanvasElement | null; failed: boolean }>({ image: null, failed: false })
  useEffect(() => {
    const abort = new AbortController()
    captureFrame(cameraId, abort.signal)
      .then((image) => !abort.signal.aborted && setState({ image, failed: false }))
      .catch(() => !abort.signal.aborted && setState({ image: null, failed: true }))
    return () => abort.abort()
  }, [cameraId])
  return state
}

function HeatPicture({ camera, data }: { camera: Camera; data: HeatmapData }) {
  const { columns, rows, seconds, observed_seconds } = data
  const { image, failed } = useBackground(camera.id)
  const background = useRef<HTMLCanvasElement>(null)
  const heat = useRef<HTMLCanvasElement>(null)
  const [pointed, setPointed] = useState<number | null>(null)
  const place = busiest(seconds, columns, rows)

  useEffect(() => {
    if (image && background.current) background.current.getContext('2d')!.drawImage(image, 0, 0)
  }, [image])
  useEffect(() => {
    heat.current!.getContext('2d')!.putImageData(new ImageData(heatColors(seconds), columns, rows), 0, 0)
  }, [seconds, columns, rows])

  const point = ({ clientX, clientY, currentTarget }: PointerEvent) => {
    const { left, top, width, height } = currentTarget.getBoundingClientRect()
    const cell = (at: number, size: number, count: number) => Math.min(count - 1, Math.max(0, Math.floor((at / size) * count)))
    setPointed(cell(clientY - top, height, rows) * columns + cell(clientX - left, width, columns))
  }
  const here = pointed === null ? null : seconds[pointed]

  return (
    <>
      <div
        className="heat-stage"
        role="img"
        aria-label={`Heatmap ${camera.name}: ${place ? `paling lama ditempati di ${place}` : 'tidak ada orang terlihat'}`}
        style={{ aspectRatio: image ? `${image.width} / ${image.height}` : '16 / 9' }}
        onPointerMove={point}
        onPointerDown={point}
        onPointerLeave={() => setPointed(null)}
      >
        {image && <canvas ref={background} className="heat-background" width={image.width} height={image.height} />}
        <canvas ref={heat} width={columns} height={rows} />
      </div>
      <div className="heat-foot muted">
        <span className="heat-legend">
          Sebentar <span className="heat-scale" /> Lama
        </span>
        <span className="heat-readout">
          {here === null
            ? place
              ? `Paling lama ditempati di ${place}. Kamera diamati selama ${duration(observed_seconds * 1000)}.`
              : `Tidak ada orang terlihat selama ${duration(observed_seconds * 1000)}.`
            : `Di titik ini: ${here > 0 ? duration(here * 1000) : 'tidak ada orang'}`}
        </span>
      </div>
      {failed && <p className="muted">Gambar kamera tidak bisa diambil, jadi heatmap tampil di latar polos.</p>}
    </>
  )
}
