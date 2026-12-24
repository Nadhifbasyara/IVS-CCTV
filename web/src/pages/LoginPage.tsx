import { useState } from 'react'
import { Navigate, useLocation } from 'react-router'
import { FormField } from '../components/FormField'
import { useSubmit } from '../components/useSubmit'
import { useTitle } from '../components/useTitle'
import { useSessionState } from '../session/session'

export function LoginPage() {
  const { status, expired, login } = useSessionState()
  const from = (useLocation().state as { from?: string } | null)?.from ?? '/'
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const { busy, error, onSubmit } = useSubmit(() => login(username, password))

  useTitle('Masuk · IVS Restoran dan Kafe')

  if (status === 'in') return <Navigate to={from} replace />
  return (
    <main className="login">
      <form className="panel" onSubmit={onSubmit}>
        <h1>
          <img src="/favicon.svg" alt="" width={40} height={40} />
          IVS Restoran dan Kafe
        </h1>
        {expired && !error && <p className="notice">Sesi habis, silakan masuk lagi</p>}
        {error && (
          <p className="notice notice-error" role="alert">
            {error}
          </p>
        )}
        <FormField
          label="Username"
          value={username}
          onChange={setUsername}
          autoComplete="username"
          autoCapitalize="none"
          autoFocus
          required
        />
        <FormField
          label="Kata sandi"
          type="password"
          value={password}
          onChange={setPassword}
          autoComplete="current-password"
          required
        />
        <button className="primary" disabled={busy}>
          Masuk
        </button>
      </form>
    </main>
  )
}
