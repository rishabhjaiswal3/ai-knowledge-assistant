import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router'
import { register } from '../api/auth'
import { useAuth } from '../auth/AuthContext'

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

export default function Register() {
  const [form, setForm] = useState({ org_name: '', email: '', password: '', confirm: '' })
  const [errors, setErrors] = useState({})
  const auth = useAuth()
  const navigate = useNavigate()

  const mutation = useMutation({
    mutationFn: register,
    onSuccess: async () => {
      await auth.refresh() // registering also logs you in (the server set the cookie)
      navigate('/dashboard', { replace: true })
    },
  })

  const update = (field) => (e) => setForm({ ...form, [field]: e.target.value })

  function validate() {
    const next = {}
    if (!form.org_name.trim()) next.org_name = 'Organization name is required'
    if (!EMAIL_RE.test(form.email.trim())) next.email = 'Enter a valid email'
    if (form.password.length < 8) next.password = 'At least 8 characters'
    if (form.confirm !== form.password) next.confirm = 'Passwords do not match'
    setErrors(next)
    return Object.keys(next).length === 0
  }

  function onSubmit(e) {
    e.preventDefault()
    if (!validate()) return
    mutation.mutate({
      org_name: form.org_name.trim(),
      email: form.email.trim(),
      password: form.password,
    })
  }

  return (
    <div className="auth-page">
      <form className="auth-card" onSubmit={onSubmit} noValidate>
        <h1>Create your organization</h1>
        <p className="muted">You'll get your own knowledge base and assistant.</p>

        <label>
          Organization name
          <input value={form.org_name} onChange={update('org_name')} placeholder="e.g. Northfield University" />
          {errors.org_name && <span className="field-error">{errors.org_name}</span>}
        </label>

        <label>
          Email
          <input type="email" autoComplete="email" value={form.email} onChange={update('email')} />
          {errors.email && <span className="field-error">{errors.email}</span>}
        </label>

        <label>
          Password
          <input type="password" autoComplete="new-password" value={form.password} onChange={update('password')} />
          {errors.password && <span className="field-error">{errors.password}</span>}
        </label>

        <label>
          Confirm password
          <input type="password" autoComplete="new-password" value={form.confirm} onChange={update('confirm')} />
          {errors.confirm && <span className="field-error">{errors.confirm}</span>}
        </label>

        {mutation.isError && <div className="form-error">{mutation.error.message}</div>}

        <button type="submit" disabled={mutation.isPending}>
          {mutation.isPending ? 'Creating…' : 'Create account'}
        </button>
        <p className="muted">Already registered? <Link to="/login">Log in</Link></p>
      </form>
    </div>
  )
}
