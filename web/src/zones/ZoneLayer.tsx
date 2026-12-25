import { useEffect, useRef, useState, type ReactNode } from 'react'
import { areaText } from '../alerts/text'
import type { Point, WorkArea, Zone, ZoneKind } from '../api/types'
import { doorArrow, labelAnchor } from './shape'

const ARROW = 28
const HEAD = 8
const LABEL = 14

type LayerProps = {
  zones: Zone[]
  /** Ukuran gambar video. */
  width: number
  height: number
  /** Di grid namanya disembunyikan, kecuali area kerja yang kosong selama jam kerja. */
  labels: boolean
  /** Status area kerja, dan waktu status itu diambil. */
  areas?: WorkArea[]
  now?: Date
  /** Isi tambahan. `unit` adalah panjang satu piksel layar di dalam SVG. */
  children?: (unit: number) => ReactNode
}

/** Zona di atas gambar kamera. Ukuran teks dan panah tetap, berapa pun lebar videonya. */
export function ZoneLayer({ zones, width, height, labels, areas = [], now, children }: LayerProps) {
  const ref = useRef<SVGSVGElement>(null)
  const [unit, setUnit] = useState(1)

  useEffect(() => {
    const svg = ref.current!
    const observer = new ResizeObserver(([{ contentRect: box }]) => {
      const scale = Math.min(box.width / width, box.height / height)
      if (scale > 0) setUnit(1 / scale)
    })
    observer.observe(svg)
    return () => observer.disconnect()
  }, [width, height])

  return (
    <svg ref={ref} className="zones" viewBox={`0 0 ${width} ${height}`}>
      {zones.map(({ id, name, kind, points }) => {
        const area = areas.find(({ zone_id }) => zone_id === id)
        const needsAttention = area?.status === 'empty' && area.on_duty
        // Nama diambil dari zona, supaya sama dengan yang baru saja diganti.
        const text = area && now ? areaText({ ...area, name }, now) : name
        const state = needsAttention ? 'zone-empty' : area?.status === 'unknown' ? 'zone-unknown' : undefined
        return (
          <g key={id} data-zone={name} className={state}>
            <ZoneShape kind={kind} points={points} closed width={width} height={height} unit={unit} />
            {(labels || needsAttention) && (
              <ZoneName name={text} at={labelAnchor(points)} width={width} height={height} unit={unit} />
            )}
          </g>
        )
      })}
      {children?.(unit)}
    </svg>
  )
}

type ShapeProps = { kind: ZoneKind; points: Point[]; closed: boolean; width: number; height: number; unit: number }

export function ZoneShape({ kind, points, closed, width, height, unit }: ShapeProps) {
  const path =
    'M' + points.map(([x, y]) => `${x * width} ${y * height}`).join('L') + (closed && kind !== 'door' ? 'Z' : '')
  let arrow = ''
  if (kind === 'door' && points.length === 2) {
    const { from, to } = doorArrow(points, width, height, ARROW * unit)
    const angle = Math.atan2(to[1] - from[1], to[0] - from[0])
    const barb = (turn: number) =>
      `${to[0] - HEAD * unit * Math.cos(angle + turn)} ${to[1] - HEAD * unit * Math.sin(angle + turn)}`
    arrow = `M${from.join(' ')}L${to.join(' ')}M${barb(0.6)}L${to.join(' ')}L${barb(-0.6)}`
  }
  // Garis gelap di bawah garis terang, supaya terlihat di gambar apa pun.
  return (
    <>
      <path className="zone-edge" d={path + arrow} />
      <path className="zone-line" d={path + arrow} />
    </>
  )
}

type NameProps = { name: string; at: Point; width: number; height: number; unit: number }

function ZoneName({ name, at, width, height, unit }: NameProps) {
  const y = at[1] * height - 6 * unit
  return (
    <text
      className="zone-name"
      x={at[0] * width}
      // Di tepi atas tidak ada tempat, jadi namanya masuk ke dalam zona.
      y={y < LABEL * unit ? y + (LABEL + 10) * unit : y}
      textAnchor={at[0] > 0.8 ? 'end' : 'start'}
      fontSize={LABEL * unit}
      strokeWidth={4 * unit}
    >
      {name}
    </text>
  )
}
