import { Navigate, Route, Routes } from 'react-router'
import { ProtectedRoute, PublicOnlyRoute } from './components/ProtectedRoute'
import DashboardLayout from './layouts/DashboardLayout'
import Login from './pages/Login'
import Register from './pages/Register'
import Placeholder from './pages/Placeholder'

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
          <Route path="knowledge-base" element={<Placeholder title="Knowledge Base" note="PDF upload comes in Feature 3." />} />
          <Route path="assistant" element={<Placeholder title="Assistant" note="Assistant URL and embed code come in Feature 6." />} />
          <Route path="usage" element={<Placeholder title="Usage" note="Analytics come in Feature 11." />} />
        </Route>
      </Route>

      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  )
}
