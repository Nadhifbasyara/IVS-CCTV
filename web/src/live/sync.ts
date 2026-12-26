export type Box = {
  x: number
  y: number
  w: number
  h: number
  conf: number
  track_id: number | null
  zone: string | null
  /** Nomor orang dari Re-ID. Selalu null untuk pegawai, dan selama orangnya belum dikenali. */
  person: number | null
}

export type BoxPacket = {
  camera: string
  t_ms: number
  rtp: number
  boxes: Box[]
  source: 'deepstream' | 'python' | 'sample' | 'marker'
}

/** Orang buatan atau kotak uji, bukan hasil deteksi. */
export const isSample = (source: BoxPacket['source']) => source === 'sample' || source === 'marker'

const RTP_TICKS_PER_MS = 90
const KEEP_MS = 10_000
const TOLERANCE_MS = 150

/** Selisih a - b. Tetap benar ketika penghitung 32-bit kembali ke nol. */
export const rtpDeltaMs = (a: number, b: number) => ((a - b) | 0) / RTP_TICKS_PER_MS

/** Paket kotak terbaru dari satu kamera, dicari berdasarkan frame yang sedang tampil. */
export class BoxBuffer {
  private packets: BoxPacket[] = []

  push(packet: BoxPacket) {
    // Setelah kamera tersambung ulang, nomor RTP melompat dan paket lama ikut terbuang.
    this.packets = this.packets.filter((old) => Math.abs(rtpDeltaMs(packet.rtp, old.rtp)) <= KEEP_MS)
    this.packets.push(packet)
  }

  newest(): BoxPacket | null {
    return this.packets.at(-1) ?? null
  }

  atRtp(rtp: number, toleranceMs = TOLERANCE_MS): BoxPacket | null {
    return this.nearest((p) => Math.abs(rtpDeltaMs(p.rtp, rtp)), toleranceMs)
  }

  atTime(tMs: number, toleranceMs = TOLERANCE_MS): BoxPacket | null {
    return this.nearest((p) => Math.abs(p.t_ms - tMs), toleranceMs)
  }

  private nearest(distance: (p: BoxPacket) => number, toleranceMs: number): BoxPacket | null {
    let best: BoxPacket | null = null
    let bestDistance = toleranceMs
    for (const packet of this.packets) {
      const d = distance(packet)
      if (d <= bestDistance) {
        best = packet
        bestDistance = d
      }
    }
    return best
  }
}
