import { Navigate, Outlet, useLocation } from 'react-router'
import { useAuth } from '../auth/AuthContext'

function FullPageLoading() {
  return <div className="auth-page"><p className="muted">Loading…</p></div>
}

export function ProtectedRoute() {
  const { isLoggedIn, isLoading } = useAuth()
  const location = useLocation()
  if (isLoading) return <FullPageLoading />
  if (!isLoggedIn) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  return <Outlet />
}

export function PublicOnlyRoute() {
  const { isLoggedIn, isLoading } = useAuth()
  if (isLoading) return <FullPageLoading />
  if (isLoggedIn) return <Navigate to="/dashboard" replace />
  return <Outlet />
}
