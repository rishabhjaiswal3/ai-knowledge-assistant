import { Navigate, Route, Routes } from 'react-router'
import { ProtectedRoute, PublicOnlyRoute } from './components/ProtectedRoute'
import DashboardLayout from './layouts/DashboardLayout'
import Login from './pages/Login'
import Register from './pages/Register'
import Placeholder from './pages/Placeholder'
import KnowledgeBase from './pages/KnowledgeBase'
import Assistant from './pages/Assistant'
import PublicAssistant from './pages/PublicAssistant'

export default function App() {
  return (
    <Routes>
      <Route element={<PublicOnlyRoute />}>
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
      </Route>

      <Route element={<ProtectedRoute />}>
        <Route path="/dashboard" element={<DashboardLayout />}>
          <Route index element={<Navigate to="knowledge-base" replace />} />
          <Route path="knowledge-base" element={<KnowledgeBase />} />
          <Route path="assistant" element={<Assistant />} />
          <Route path="usage" element={<Placeholder title="Usage" note="Analytics come in Feature 11." />} />
        </Route>
      </Route>

      {/* Public, no login: visitors open the assistant link */}
      <Route path="/a/:token" element={<PublicAssistant />} />

      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  )
}
