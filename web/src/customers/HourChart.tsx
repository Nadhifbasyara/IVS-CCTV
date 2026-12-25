import { useState } from 'react'
import { clock } from '../alerts/text'
import type { Hour } from '../api/types'
import { hourTicks } from '../staff/timeline'
import { chartText, hasStarted, niceMax } from './hours'

const HOUR = 3_600_000
const NO_DATA = 'tidak ada data'

type Props = { hours: Hour[]; now: Date; timezone: string }

export function HourChart({ hours, now, timezone }: Props) {
  const [pointed, setPointed] = useState<number | null>(null)
  if (hours.length === 0) return null
  const top = Math.max(...hours.map(({ visitors }) => visitors ?? 0))
  const max = niceMax(top)
  const start = Date.parse(hours[0].starts_at)
  const end = start + hours.length * HOUR
  const position = (at: number) => ((at - start) / (end - start)) * 100
  const active = pointed === null ? undefined : hours[pointed]
  const anyUnknown = hours.some((hour) => hour.visitors === null && hasStarted(hour, now))

  return (
    <div className="hour-chart">
      <div className="chart-area" onPointerLeave={() => setPointed(null)}>
        <span className="chart-max muted" aria-hidden>
          {max}
        </span>
        <div className="chart-plot" role="img" aria-label={chartText(hours, now, timezone)}>
          {hours.map((hour, index) => {
            const unknown = hour.visitors === null && hasStarted(hour, now)
            return (
              <div
                key={hour.starts_at}
                className={`bar-column${unknown ? ' unknown' : ''}${index === pointed ? ' pointed' : ''}`}
                onPointerEnter={() => setPointed(index)}
              >
                {hour.visitors !== null && <span className="bar" style={{ height: `${(hour.visitors / max) * 100}%` }} />}
              </div>
            )
          })}
        </div>
        {active && hasStarted(active, now) && (
          <div
            className="chart-tip"
            aria-hidden
            // Di tepi, keterangannya digeser ke dalam supaya tidak terpotong.
            style={{ left: `${position(Date.parse(active.starts_at) + HOUR / 2)}%`, transform: `translateX(-${((pointed! + 0.5) / hours.length) * 100}%)` }}
          >
            <strong>
              {clock(active.starts_at, timezone)}–{clock(new Date(Date.parse(active.starts_at) + HOUR).toISOString(), timezone)}
            </strong>
            <span>{active.visitors === null ? 'Tidak ada data' : `${active.visitors} pengunjung`}</span>
            {!!active.returning && <span className="muted">{active.returning} kembali</span>}
          </div>
        )}
      </div>
      <div className="ticks" aria-hidden>
        {hourTicks(new Date(start), new Date(end)).map((tick) => {
          const left = position(tick.getTime())
          return (
            <span key={tick.getTime()} style={{ left: `${left}%`, transform: `translateX(-${left < 8 ? 0 : left > 92 ? 100 : 50}%)` }}>
              {clock(tick.toISOString(), timezone)}
            </span>
          )
        })}
      </div>
      {anyUnknown && (
        <p className="legend muted">
          <span className="swatch segment-unknown" /> Tidak ada data
        </p>
      )}
      <details>
        <summary>Lihat sebagai tabel</summary>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">Jam</th>
                <th scope="col">Pengunjung</th>
                <th scope="col">Kembali</th>
              </tr>
            </thead>
            <tbody>
              {hours
                .filter((hour) => hasStarted(hour, now))
                .map(({ starts_at, visitors, returning }) => (
                  <tr key={starts_at}>
                    <th scope="row">{clock(starts_at, timezone)}</th>
                    <td>{visitors ?? NO_DATA}</td>
                    <td>{returning ?? NO_DATA}</td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      </details>
    </div>
  )
}
