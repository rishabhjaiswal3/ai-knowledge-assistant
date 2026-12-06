import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Link, useLocation, useNavigate } from 'react-router'
import { login } from '../api/auth'
import { useAuth } from '../auth/AuthContext'

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

export default function Login() {
  const [form, setForm] = useState({ email: '', password: '' })
  const [errors, setErrors] = useState({})
  const auth = useAuth()
  const navigate = useNavigate()
  const location = useLocation()

  const mutation = useMutation({
    mutationFn: login,
    onSuccess: async () => {
      await auth.refresh() // the server set the cookie; load who we are
      navigate(location.state?.from || '/dashboard', { replace: true })
    },
  })

  const update = (field) => (e) => setForm({ ...form, [field]: e.target.value })

  function validate() {
    const next = {}
    if (!EMAIL_RE.test(form.email.trim())) next.email = 'Enter a valid email'
    if (!form.password) next.password = 'Enter your password'
    setErrors(next)
    return Object.keys(next).length === 0
  }

  function onSubmit(e) {
    e.preventDefault()
    if (validate()) mutation.mutate({ email: form.email.trim(), password: form.password })
  }

  return (
    <div className="auth-page">
      <form className="auth-card" onSubmit={onSubmit} noValidate>
        <h1>Log in</h1>
        <p className="muted">Manage your organization's knowledge base and assistant.</p>

        <label>
          Email
          <input type="email" autoComplete="email" value={form.email} onChange={update('email')} />
          {errors.email && <span className="field-error">{errors.email}</span>}
        </label>

        <label>
          Password
          <input type="password" autoComplete="current-password" value={form.password} onChange={update('password')} />
          {errors.password && <span className="field-error">{errors.password}</span>}
        </label>

        {mutation.isError && <div className="form-error">{mutation.error.message}</div>}

        <button type="submit" disabled={mutation.isPending}>
          {mutation.isPending ? 'Logging in…' : 'Log in'}
        </button>
        <p className="muted">No account yet? <Link to="/register">Create one</Link></p>
      </form>
    </div>
  )
}
