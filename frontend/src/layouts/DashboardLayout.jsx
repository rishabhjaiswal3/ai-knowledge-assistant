import { NavLink, Outlet, useNavigate } from 'react-router'
import { useAuth } from '../auth/AuthContext'

const NAV = [
  { to: '/dashboard/knowledge-base', label: 'Knowledge Base' },
  { to: '/dashboard/assistant', label: 'Assistant' },
  { to: '/dashboard/usage', label: 'Usage' },
]

export default function DashboardLayout() {
  const { me, logout } = useAuth()
  const navigate = useNavigate()

  async function onLogout() {
    await logout()
    navigate('/login', { replace: true })
  }

  return (
    <div className="dash">
      <header className="dash-header">
        <div className="dash-org">{me.org_name}</div>
        <div className="dash-user">
          <span className="muted">{me.email}</span>
          <button type="button" className="secondary" onClick={onLogout}>Log out</button>
        </div>
      </header>

      <div className="dash-body">
        <nav className="dash-nav">
          {NAV.map((item) => (
            <NavLink key={item.to} to={item.to}>{item.label}</NavLink>
          ))}
        </nav>
        <main className="dash-main">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
