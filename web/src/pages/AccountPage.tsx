import { useState } from 'react'
import { api, ApiError } from '../api/client'
import { FormField } from '../components/FormField'
import { TelegramPanel } from '../components/TelegramPanel'
import { useSubmit } from '../components/useSubmit'
import { useTitle } from '../components/useTitle'
import { useSession } from '../session/session'
import { ROLE_NAMES } from './roles'

export function AccountPage() {
  const { user } = useSession()
  useTitle('Akun · IVS Restoran dan Kafe')
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [repeat, setRepeat] = useState('')
  const [done, setDone] = useState(false)
  const { busy, error, onSubmit } = useSubmit(async () => {
    setDone(false)
    if (next !== repeat) throw new ApiError(0, 'Kata sandi baru tidak sama')
    await api('POST', '/me/password', { current, new: next })
    setCurrent('')
    setNext('')
    setRepeat('')
    setDone(true)
  })

  return (
    <>
      <h1>Akun</h1>
      <p>
        {user.name} <span className="muted">({user.username})</span>, {ROLE_NAMES[user.role]}
      </p>
      <div className="account">
        <TelegramPanel />
        <form className="panel narrow" onSubmit={onSubmit}>
          <h2>Ganti kata sandi</h2>
          {error && (
            <p className="notice notice-error" role="alert">
              {error}
            </p>
          )}
          {done && (
            <p className="notice" role="status">
              Kata sandi sudah diganti. Perangkat lain perlu masuk lagi.
            </p>
          )}
          <FormField
            label="Kata sandi sekarang"
            type="password"
            value={current}
            onChange={setCurrent}
            autoComplete="current-password"
            required
          />
          <FormField
            label="Kata sandi baru"
            type="password"
            hint="Minimal 8 karakter"
            value={next}
            onChange={setNext}
            autoComplete="new-password"
            required
          />
          <FormField
            label="Ulangi kata sandi baru"
            type="password"
            value={repeat}
            onChange={setRepeat}
            autoComplete="new-password"
            required
          />
          <button className="primary" disabled={busy}>
            Ganti kata sandi
          </button>
        </form>
      </div>
    </>
  )
}
