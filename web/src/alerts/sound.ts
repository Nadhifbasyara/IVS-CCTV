const RESUME_MS = 300

let context: AudioContext | null = null

/** Apakah browser mengizinkan suara. Biasanya baru boleh setelah halaman diklik. */
export async function canPlay(): Promise<boolean> {
  try {
    context ??= new AudioContext()
    if (context.state !== 'running') {
      // Selama diblokir, janji dari resume() tidak pernah selesai.
      await Promise.race([context.resume(), new Promise((resolve) => setTimeout(resolve, RESUME_MS))])
    }
    return context.state === 'running'
  } catch {
    return false
  }
}

/** Dua nada pendek. False jika diblokir browser. */
export async function play(): Promise<boolean> {
  if (!(await canPlay()) || !context) return false
  for (const [frequency, start] of [[660, 0], [880, 0.2]]) {
    const at = context.currentTime + start
    const tone = context.createOscillator()
    const volume = context.createGain()
    tone.frequency.value = frequency
    volume.gain.setValueAtTime(0.25, at)
    volume.gain.exponentialRampToValueAtTime(0.001, at + 0.18)
    tone.connect(volume).connect(context.destination)
    tone.start(at)
    tone.stop(at + 0.2)
  }
  return true
}
