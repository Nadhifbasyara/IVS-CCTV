import { ChevronLeft, ChevronRight } from 'lucide-react'
import { fullDate } from '../alerts/text'
import { shiftDay } from './day'

type Props = { day: string; today: string; goTo: (day: string) => void }

export function DayPicker({ day, today, goTo }: Props) {
  return (
    <div className="day-picker">
      <button aria-label="Hari sebelumnya" onClick={() => goTo(shiftDay(day, -1))}>
        <ChevronLeft size={18} aria-hidden />
      </button>
      <span aria-live="polite">{fullDate(new Date(`${day}T00:00:00Z`), 'UTC')}</span>
      <button aria-label="Hari berikutnya" disabled={day >= today} onClick={() => goTo(shiftDay(day, 1))}>
        <ChevronRight size={18} aria-hidden />
      </button>
    </div>
  )
}
