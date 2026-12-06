import { useCallback, useState } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router'
import { useAuth } from '../auth/AuthContext'
import AssistantDrawer from '../components/AssistantDrawer'

const NAV = [
  { to: '/dashboard/knowledge-base', label: 'Knowledge Base', icon: '📚' },
  { to: '/dashboard/assistant', label: 'Assistant', icon: '🔗' },
  { to: '/dashboard/usage', label: 'Usage', icon: '📊' },
]

export default function DashboardLayout() {
  const { me, logout } = useAuth()
  const navigate = useNavigate()
  const [assistantOpen, setAssistantOpen] = useState(false)
  const openAssistant = useCallback(() => setAssistantOpen(true), [])
  const closeAssistant = useCallback(() => setAssistantOpen(false), [])

  async function onLogout() {
    await logout()
    navigate('/login', { replace: true })
  }

  return (
    <div className="dash">
      <header className="dash-header">
        <div className="dash-org">{me.org_name}</div>
        <div className="dash-user">
          <button type="button" className="try-btn" onClick={openAssistant}>💬 Try assistant</button>
          <span className="muted">{me.email}</span>
          <button type="button" className="secondary" onClick={onLogout}>Log out</button>
        </div>
      </header>

      <div className="dash-body">
        <nav className="dash-nav">
          {NAV.map((item) => (
            <NavLink key={item.to} to={item.to}>
              <span aria-hidden>{item.icon}</span> {item.label}
            </NavLink>
          ))}
        </nav>
        <main className="dash-main">
          <Outlet context={{ openAssistant }} />
        </main>
      </div>

      <AssistantDrawer open={assistantOpen} onClose={closeAssistant} />
    </div>
  )
}
