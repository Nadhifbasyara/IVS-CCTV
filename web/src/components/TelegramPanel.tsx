import { useEffect, useState } from 'react'
import { api, errorMessage } from '../api/client'
import type { TelegramStatus } from '../api/types'
import { useApi } from '../api/useApi'

const PATH = '/me/telegram'
const WAITING_REFRESH_MS = 3_000
const LINK_LIFETIME_MS = 10 * 60_000

export function TelegramPanel() {
  const [url, setUrl] = useState<string | null>(null)
  const { data: status, error: loadError, reload, update } = useApi<TelegramStatus>(PATH, url ? WAITING_REFRESH_MS : undefined)
  const [busy, setBusy] = useState(false)
  const [failure, setFailure] = useState<string | null>(null)
  const linked = status?.linked ?? false
  const waiting = url !== null && !linked

  useEffect(() => {
    if (url === null) return
    const timer = setTimeout(() => setUrl(null), LINK_LIFETIME_MS)
    return () => clearTimeout(timer)
  }, [url])

  const run = async (action: () => Promise<void>) => {
    setBusy(true)
    setFailure(null)
    try {
      await action()
    } catch (reason) {
      setFailure(errorMessage(reason))
    } finally {
      setBusy(false)
    }
  }
  const connect = () => {
    // Tab dibuka langsung saat diklik. Setelah menunggu server, browser akan memblokirnya.
    const tab = window.open('', '_blank')
    void run(async () => {
      try {
        const link = await api<{ url: string }>('POST', `${PATH}/link`)
        setUrl(link.url)
        if (tab) {
          tab.opener = null
          tab.location.href = link.url
        }
      } catch (reason) {
        tab?.close()
        throw reason
      }
    })
  }
  const change = (enabled: boolean) =>
    run(async () => {
      const next = await api<TelegramStatus>('PATCH', PATH, { enabled })
      update(() => next)
    })
  const disconnect = () =>
    run(async () => {
      await api('DELETE', PATH)
      setUrl(null)
      await reload()
    })

  return (
    <section className="panel narrow" aria-label="Telegram">
      <h2>Telegram</h2>
      {(failure ?? loadError) && (
        <p className="notice notice-error" role="alert">
          {failure ?? loadError}
        </p>
      )}
      {!status && !loadError && <p>Memuat…</p>}
      {status && !status.available && <p>Telegram belum disiapkan di server. Alert tetap tampil di website.</p>}
      {status?.available && linked && (
        <>
          <p>Akun ini terhubung dengan Telegram.</p>
          <label className="check">
            <input
              type="checkbox"
              checked={status.enabled}
              disabled={busy}
              onChange={(event) => void change(event.target.checked)}
            />
            Kirim alert ke Telegram
          </label>
          <button disabled={busy} onClick={disconnect}>
            Putuskan
          </button>
        </>
      )}
      {status?.available && !linked && (
        <>
          <p>
            <strong>Belum terhubung.</strong> Hubungkan untuk menerima alert area kosong dan kamera terputus.
          </p>
          {waiting && (
            <p className="notice" role="status">
              Menunggu Anda menekan “Start” di Telegram. Tidak terbuka?{' '}
              <a href={url} target="_blank" rel="noreferrer">
                Buka Telegram
              </a>
            </p>
          )}
          <button className="primary" disabled={busy} onClick={connect}>
            Hubungkan Telegram
          </button>
          <small className="muted">Memblokir bot juga memutus sambungan ini.</small>
        </>
      )}
    </section>
  )
}
