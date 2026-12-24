import { useState, type FormEvent } from 'react'
import { errorMessage } from '../api/client'

/** Menjalankan `action` saat formulir dikirim, dan menyimpan pesan kesalahannya. */
export function useSubmit(action: () => Promise<void>) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault()
    if (busy) return
    setBusy(true)
    setError(null)
    try {
      await action()
    } catch (failure) {
      setError(errorMessage(failure))
    } finally {
      setBusy(false)
    }
  }
  return { busy, error, onSubmit }
}
