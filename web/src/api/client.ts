export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

const READ_TIMEOUT_MS = 8000

let sessionExpired: (() => void) | null = null

/** Dipanggil setiap kali server menjawab 401. */
export function setSessionExpiredHandler(handler: (() => void) | null) {
  sessionExpired = handler
}

export async function api<T = void>(method: string, path: string, body?: unknown): Promise<T> {
  let response: Response
  let text: string
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
      // Hanya membaca yang dibatasi. Perubahan yang dibatalkan bisa saja sudah tersimpan.
      signal: method === 'GET' ? AbortSignal.timeout(READ_TIMEOUT_MS) : undefined,
    })
    text = await response.text()
  } catch {
    throw new ApiError(0, 'Tidak bisa terhubung ke server')
  }
  if (!response.ok) {
    if (response.status === 401) sessionExpired?.()
    throw new ApiError(response.status, errorDetail(text))
  }
  return (text ? JSON.parse(text) : undefined) as T
}

function errorDetail(text: string): string {
  try {
    const { detail } = JSON.parse(text)
    if (typeof detail === 'string') return detail
  } catch {
    // Bukan JSON, misalnya halaman error dari proxy.
  }
  return 'Terjadi kesalahan di server'
}

export const errorMessage = (error: unknown) =>
  error instanceof ApiError ? error.message : 'Terjadi kesalahan di aplikasi'
