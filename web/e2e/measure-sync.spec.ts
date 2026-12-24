import { expect, test, type Page } from '@playwright/test'
import { openCamera } from './accounts'
import { compose } from './docker'
import { hideRtpTimestamp } from './helpers'

// Aliran `marker`: kotak merah bergerak 200 piksel per detik dari x=0 sampai x=1180.
const PIXELS_PER_SECOND = 200
const EDGE = 100
const SECONDS = Number(process.env.MEASURE_SECONDS ?? 60)

type Sample = { actual: number; drawn: number | null }

function collect(page: Page): Promise<Sample[]> {
  return page.evaluate(
    ({ seconds, edge }) =>
      new Promise<Sample[]>((resolve) => {
        const video = document.querySelector('video')!
        const canvas = new OffscreenCanvas(1280, 1)
        const ctx = canvas.getContext('2d', { willReadFrequently: true })!
        const samples: Sample[] = []
        const end = performance.now() + seconds * 1000

        // Tepi kiri kotak merah, dibaca dari piksel video yang sedang tampil.
        const redLeft = () => {
          ctx.drawImage(video, 0, 360, 1280, 1, 0, 0, 1280, 1)
          const { data } = ctx.getImageData(0, 0, 1280, 1)
          for (let x = 0; x < 1280; x++) {
            if (data[x * 4] > 180 && data[x * 4 + 1] < 80 && data[x * 4 + 2] < 80) return x
          }
          return null
        }

        const onFrame = () => {
          const actual = redLeft()
          // Dibaca setelah pemutar selesai menggambar frame yang sama.
          setTimeout(() => {
            const box = (window as any).__ivsDebug?.box
            if (actual !== null && actual >= edge && actual <= 1180 - edge) {
              samples.push({ actual, drawn: box ? box.x * 1280 : null })
            }
          })
          if (performance.now() < end) video.requestVideoFrameCallback(onFrame)
          else setTimeout(() => resolve(samples), 50)
        }
        video.requestVideoFrameCallback(onFrame)
      }),
    { seconds: SECONDS, edge: EDGE },
  )
}

function summarize(mode: string, samples: Sample[]) {
  const errors = samples
    .filter((s) => s.drawn !== null)
    .map((s) => (Math.abs(s.actual - s.drawn!) / PIXELS_PER_SECOND) * 1000)
    .sort((a, b) => a - b)
  const at = (p: number) => Math.round(errors[Math.min(errors.length - 1, Math.floor(errors.length * p))])
  const result = {
    mode,
    detik: SECONDS,
    sampel: samples.length,
    tanpaKotakPersen: Math.round(((samples.length - errors.length) / samples.length) * 1000) / 10,
    median: at(0.5),
    p90: at(0.9),
    p95: at(0.95),
    maks: at(1),
  }
  console.log(`HASIL ${JSON.stringify(result)}`)
  return result
}

test.describe.configure({ timeout: (SECONDS + 60) * 1000 })

// Kotak yang diukur harus hasil mencari kotak merah, bukan orang buatan.
test.beforeAll(() => void compose(['up', '-d', '--no-deps', 'engine'], { ENGINE_MODE: 'marker' }))
test.afterAll(() => void compose(['up', '-d', '--no-deps', 'engine'], { ENGINE_MODE: 'sample' }))

test('selisih kotak dan video paling banyak 300 ms', async ({ browser }) => {
  const open = async () => (await browser.newContext()).newPage()
  const [exactPage, fixedPage] = await Promise.all([open(), open()])
  await fixedPage.addInitScript(hideRtpTimestamp)
  await Promise.all([openCamera(exactPage, 'Kamera Uji'), openCamera(fixedPage, 'Kamera Uji')])
  await exactPage.waitForFunction(() => (window as any).__ivsDebug?.box != null, null, { timeout: 30_000 })
  expect(await exactPage.evaluate(() => (window as any).__ivsDebug.mode)).toBe('exact')
  await expect(fixedPage.getByText('Sinkronisasi perkiraan')).toBeVisible({ timeout: 20_000 })

  const [exactSamples, fixedSamples] = await Promise.all([collect(exactPage), collect(fixedPage)])
  const exact = summarize('exact', exactSamples)
  const fixed = summarize('fixed', fixedSamples)
  expect(exact.sampel).toBeGreaterThan(SECONDS * 10)
  expect(exact.tanpaKotakPersen).toBeLessThan(5)
  expect(exact.p90).toBeLessThanOrEqual(300)
  expect(fixed.sampel).toBeGreaterThan(SECONDS * 10)
})
