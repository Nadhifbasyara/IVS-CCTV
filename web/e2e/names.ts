/** Nama untuk data yang dibuat tes. */
export const unique = (prefix: string) => `e2e-${prefix}-${Date.now().toString(36)}${Math.floor(Math.random() * 1000)}`

/** Hanya cocok dengan hasil `unique()`. Dipakai teardown untuk menghapus. */
export const CREATED = '^e2e-(Toko|Kamera|Zona|pegawai|sari|admin)-[0-9a-z]{9,12}( baru)?$'
