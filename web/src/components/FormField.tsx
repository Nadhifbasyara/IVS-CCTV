import { useId, type InputHTMLAttributes } from 'react'

type Props = Omit<InputHTMLAttributes<HTMLInputElement>, 'onChange' | 'value'> & {
  label: string
  hint?: string
  value: string
  onChange: (value: string) => void
}

export function FormField({ label, hint, value, onChange, ...input }: Props) {
  const id = useId()
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <input
        {...input}
        id={id}
        value={value}
        aria-describedby={hint && `${id}-hint`}
        // Tanpa ini pesannya memakai bahasa browser.
        onInvalid={({ currentTarget: field }) => {
          const { valueMissing, rangeUnderflow, rangeOverflow, stepMismatch, badInput } = field.validity
          if (valueMissing || badInput) field.setCustomValidity(`${label} belum diisi`)
          else if (rangeUnderflow || rangeOverflow || stepMismatch) {
            field.setCustomValidity(`Isi angka bulat ${field.min} sampai ${field.max}`)
          }
        }}
        onChange={(event) => {
          event.target.setCustomValidity('')
          onChange(event.target.value)
        }}
      />
      {hint && (
        <small id={`${id}-hint`} className="muted">
          {hint}
        </small>
      )}
    </div>
  )
}
