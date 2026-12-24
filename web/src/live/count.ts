const WINDOW_MS = 1000

/** Jumlah orang satu detik terakhir. Null berarti tidak terukur, bukan nol orang. */
export class PeopleCounter {
  private samples: { at: number; people: number }[] = []

  add(at: number, people: number | null) {
    if (people !== null) this.samples.push({ at, people })
    this.forget(at)
  }

  /** Nilai tengah, supaya satu deteksi yang meleset tidak membuat angkanya berkedip. */
  value(now: number): number | null {
    this.forget(now)
    const sorted = this.samples.map(({ people }) => people).sort((a, b) => a - b)
    return sorted[Math.floor(sorted.length / 2)] ?? null
  }

  private forget(now: number) {
    this.samples = this.samples.filter(({ at }) => now - at <= WINDOW_MS)
  }
}

export type Count = { people: number; sample: boolean }

export function describeCount(count: Count | null): string {
  if (count === null) return 'Jumlah orang tidak diketahui'
  const text = count.people === 0 ? 'Tidak ada orang terlihat' : `${count.people} orang terlihat`
  return count.sample ? `${text} (contoh)` : text
}
