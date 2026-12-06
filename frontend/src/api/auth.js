import { apiFetch } from './client'

export const register = (data) => apiFetch('/api/auth/register', { method: 'POST', body: data })
export const login = (data) => apiFetch('/api/auth/login', { method: 'POST', body: data })
export const logout = () => apiFetch('/api/auth/logout', { method: 'POST' })
export const getMe = () => apiFetch('/api/admin/me')
