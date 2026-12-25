import { BrowserRouter, Navigate, Route, Routes } from 'react-router'
import { AppLayout } from './layout/AppLayout'
import { Only } from './layout/Only'
import { AccountPage } from './pages/AccountPage'
import { AlertsPage } from './pages/AlertsPage'
import { CamerasPage } from './pages/CamerasPage'
import { CustomersPage } from './pages/CustomersPage'
import { LivePage } from './pages/LivePage'
import { LoginPage } from './pages/LoginPage'
import { StaffPage } from './pages/StaffPage'
import { StoresPage } from './pages/StoresPage'
import { SummaryPage } from './pages/SummaryPage'
import { UsersPage } from './pages/UsersPage'
import { ZonesPage } from './pages/ZonesPage'
import { SessionProvider } from './session/SessionProvider'

export default function App() {
  return (
    <BrowserRouter>
      <SessionProvider>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route element={<AppLayout />}>
            <Route path="/ringkasan" element={<SummaryPage />} />
            <Route path="/live/:cameraId?" element={<LivePage />} />
            <Route path="/alert" element={<AlertsPage />} />
            <Route path="/pelanggan" element={<Only roles={['superadmin', 'admin']}><CustomersPage /></Only>} />
            <Route path="/pegawai" element={<Only roles={['superadmin', 'admin']}><StaffPage /></Only>} />
            <Route path="/pengaturan/kamera" element={<Only roles={['superadmin', 'admin']}><CamerasPage /></Only>} />
            <Route path="/pengaturan/kamera/:cameraId/zona" element={<Only roles={['superadmin', 'admin']}><ZonesPage /></Only>} />
            <Route path="/pengaturan/pengguna" element={<Only roles={['superadmin', 'admin']}><UsersPage /></Only>} />
            <Route path="/toko" element={<Only roles={['superadmin']}><StoresPage /></Only>} />
            <Route path="/akun" element={<AccountPage />} />
            <Route path="*" element={<Navigate to="/ringkasan" replace />} />
          </Route>
        </Routes>
      </SessionProvider>
    </BrowserRouter>
  )
}
