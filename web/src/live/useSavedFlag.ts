import { useState } from 'react'

/** Pilihan menyala atau mati yang diingat browser ini. */
export function useSavedFlag(key: string, initial = true): [boolean, (value: boolean) => void] {
  const [value, setValue] = useState(() => (localStorage.getItem(key) ?? (initial ? '1' : '0')) === '1')
  const change = (next: boolean) => {
    localStorage.setItem(key, next ? '1' : '0')
    setValue(next)
  }
  return [value, change]
}
