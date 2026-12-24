import { useEffect } from 'react'

/** Judul tab selama halaman ini terbuka. */
export function useTitle(title: string | null) {
  useEffect(() => {
    if (title === null) return
    const before = document.title
    document.title = title
    return () => {
      document.title = before
    }
  }, [title])
}
