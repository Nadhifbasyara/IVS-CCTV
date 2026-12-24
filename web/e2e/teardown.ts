import { compose } from './docker'

// Menghapus data yang dibuat `unique()`. Data contoh dan data lain tidak disentuh.
const NAME = `'^(Toko|Kamera|pegawai|sari|admin)-[0-9a-z]{9,12}( baru)?$'`

export default function teardown() {
  const sql = `
    DELETE FROM login_sessions WHERE user_id IN (SELECT id FROM users WHERE username ~ ${NAME});
    DELETE FROM users WHERE username ~ ${NAME};
    DELETE FROM cameras WHERE name ~ ${NAME};
    DELETE FROM stores WHERE name ~ ${NAME};`
  compose(['exec', '-T', 'db', 'psql', '-qU', 'ivs', '-d', 'ivs', '-v', 'ON_ERROR_STOP=1', '-c', sql])
}
