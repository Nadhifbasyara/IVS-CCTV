import type { ReactNode } from 'react'
import { Dialog } from './Dialog'
import { useSubmit } from './useSubmit'

type Props = {
  title: string
  submitLabel?: string
  danger?: boolean
  /** Dialog ditutup setelah berhasil. Jika gagal, pesannya tampil di dialog. */
  onSubmit: () => Promise<void>
  onClose: () => void
  children: ReactNode
}

export function DialogForm({ title, submitLabel = 'Simpan', danger, onSubmit, onClose, children }: Props) {
  const form = useSubmit(async () => {
    await onSubmit()
    onClose()
  })
  return (
    <Dialog title={title} onClose={onClose}>
      <form className="dialog-form" onSubmit={form.onSubmit}>
        {form.error && (
          <p className="notice notice-error" role="alert">
            {form.error}
          </p>
        )}
        {children}
        <div className="actions">
          <button type="button" onClick={onClose}>
            Batal
          </button>
          <button className={danger ? 'danger' : 'primary'} disabled={form.busy}>
            {submitLabel}
          </button>
        </div>
      </form>
    </Dialog>
  )
}
