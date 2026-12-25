import { compose } from './docker'

import { CREATED } from './names'

export default function teardown() {
  // Toko buatan tes dihapus beserta isinya. Data contoh dan data lain tidak disentuh.
  const stores = `SELECT id FROM stores WHERE name ~ '${CREATED}'`
  const users = `SELECT id FROM users WHERE username ~ '${CREATED}' OR store_id IN (${stores})`
  const sql = `
    DELETE FROM login_sessions WHERE user_id IN (${users});
    DELETE FROM alerts WHERE subject ~ '${CREATED}' OR store_id IN (${stores});
    DELETE FROM users WHERE id IN (${users});
    DELETE FROM zones WHERE name ~ '${CREATED}';
    DELETE FROM cameras WHERE name ~ '${CREATED}' OR store_id IN (${stores});
    DELETE FROM stores WHERE id IN (${stores});`
  compose(['exec', '-T', 'db', 'psql', '-qU', 'ivs', '-d', 'ivs', '-v', 'ON_ERROR_STOP=1', '-c', sql])
}
