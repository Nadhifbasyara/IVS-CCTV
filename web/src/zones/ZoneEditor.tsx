import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent, type ReactNode } from 'react'
import type { Point, Zone } from '../api/types'
import { click, move, type Draft } from './draft'
import { ZoneLayer, ZoneShape } from './ZoneLayer'

const CLICK_RADIUS = 12
const GRAB_RADIUS = 22
const STEP = 0.01
const ARROWS: Record<string, Point> = {
  ArrowLeft: [-STEP, 0],
  ArrowRight: [STEP, 0],
  ArrowUp: [0, -STEP],
  ArrowDown: [0, STEP],
}

type Props = {
  image: HTMLCanvasElement
  /** Zona lain di kamera ini, sebagai patokan. */
  zones: Zone[]
  draft: Draft | null
  onChange: (change: (draft: Draft) => Draft) => void
}

/** Gambar kamera tempat menggambar satu zona. */
export function ZoneEditor({ image, zones, draft, onChange }: Props) {
  const { width, height } = image
  const canvas = useRef<HTMLCanvasElement>(null)
  const [dragged, setDragged] = useState<number | null>(null)

  useEffect(() => {
    canvas.current!.getContext('2d')!.drawImage(image, 0, 0)
  }, [image])

  /** Letak penunjuk di gambar, dan jarak `pixels` layar terhadap ukuran gambar. */
  const locate = (event: { clientX: number; clientY: number; currentTarget: Element }, pixels: number) => {
    const box = event.currentTarget.getBoundingClientRect()
    const point: Point = [(event.clientX - box.left) / box.width, (event.clientY - box.top) / box.height]
    const radius: Point = [pixels / box.width, pixels / box.height]
    return { point, radius }
  }

  const grab = (event: PointerEvent<HTMLDivElement>) => {
    if (!draft?.closed || event.button !== 0) return
    const { point, radius } = locate(event, GRAB_RADIUS)
    const distances = draft.points.map(([x, y]) => Math.hypot((x - point[0]) / radius[0], (y - point[1]) / radius[1]))
    const nearest = distances.indexOf(Math.min(...distances))
    if (distances[nearest] > 1) return
    event.currentTarget.setPointerCapture(event.pointerId)
    setDragged(nearest)
  }
  const drag = (event: PointerEvent<HTMLDivElement>) => {
    if (dragged === null) return
    const { point } = locate(event, 0)
    onChange((current) => move(current, dragged, point))
  }
  const release = () => setDragged(null)

  const nudge = (event: KeyboardEvent, index: number) => {
    const step = ARROWS[event.key]
    if (!step) return
    event.preventDefault()
    onChange((current) => {
      const [x, y] = current.points[index]
      return move(current, index, [x + step[0], y + step[1]])
    })
  }

  const points = (unit: number): ReactNode =>
    draft && (
      <g className="zone-draft">
        {draft.points.length > 0 && <ZoneShape {...draft} width={width} height={height} unit={unit} />}
        {draft.points.map(([x, y], index) => (
          <circle
            key={index}
            className="zone-point"
            cx={x * width}
            cy={y * height}
            r={7 * unit}
            tabIndex={0}
            role="button"
            aria-label={`Titik ${index + 1} dari ${draft.points.length}`}
            aria-description="Geser dengan tombol panah"
            onKeyDown={(event) => nudge(event, index)}
          />
        ))}
      </g>
    )

  return (
    <div
      className={draft ? 'zone-stage drawing' : 'zone-stage'}
      style={{ aspectRatio: `${width} / ${height}`, maxWidth: `calc((100dvh - 200px) * ${width / height})` }}
      onClick={(event) => {
        const { point, radius } = locate(event, CLICK_RADIUS)
        if (draft) onChange((current) => click(current, point, radius))
      }}
      onPointerDown={grab}
      onPointerMove={drag}
      onPointerUp={release}
      onPointerCancel={release}
    >
      <canvas ref={canvas} width={width} height={height} />
      <ZoneLayer zones={zones} width={width} height={height} labels>
        {points}
      </ZoneLayer>
    </div>
  )
}
