import { useEffect, useState } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { api } from './api.js'
import AuthForm from './pages/AuthForm.jsx'
import ForgotPassword from './pages/ForgotPassword.jsx'
import Gallery from './pages/Gallery.jsx'
import ResetPassword from './pages/ResetPassword.jsx'

export default function App() {
  const [user, setUser] = useState(undefined) // undefined = still checking, null = logged out
  const location = useLocation()

  // Re-check the session on every navigation, so Back after log out can't show the gallery (TS-11).
  useEffect(() => {
    api.me().then((b) => setUser(b.user)).catch(() => setUser(null))
  }, [location.key])

  if (user === undefined) return <div className="center muted">Loading…</div>

  return (
    <Routes>
      <Route path="/login" element={user ? <Navigate to="/" replace /> : <AuthForm mode="login" onAuth={setUser} />} />
      <Route path="/register" element={user ? <Navigate to="/" replace /> : <AuthForm mode="register" onAuth={setUser} />} />
      <Route path="/forgot-password" element={<ForgotPassword />} />
      <Route path="/reset-password" element={<ResetPassword />} />
      <Route path="/" element={user ? <Gallery user={user} onLogout={() => setUser(null)} /> : <Navigate to="/login" replace />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
