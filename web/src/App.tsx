import { BrowserRouter, Navigate, Route, Routes } from 'react-router'
import { AppLayout } from './layout/AppLayout'
import { AccountPage } from './pages/AccountPage'
import { LivePage } from './pages/LivePage'
import { LoginPage } from './pages/LoginPage'
import { SessionProvider } from './session/SessionProvider'

export default function App() {
  return (
    <BrowserRouter>
      <SessionProvider>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route element={<AppLayout />}>
            <Route path="/live/:cameraId?" element={<LivePage />} />
            <Route path="/akun" element={<AccountPage />} />
            <Route path="*" element={<Navigate to="/live" replace />} />
          </Route>
        </Routes>
      </SessionProvider>
    </BrowserRouter>
  )
}
