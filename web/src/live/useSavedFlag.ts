import { useState } from 'react'

/** Pilihan menyala atau mati yang diingat browser ini. Awalnya menyala. */
export function useSavedFlag(key: string): [boolean, (value: boolean) => void] {
  const [value, setValue] = useState(() => localStorage.getItem(key) !== '0')
  const change = (next: boolean) => {
    localStorage.setItem(key, next ? '1' : '0')
    setValue(next)
  }
  return [value, change]
}
