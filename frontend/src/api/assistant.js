import { apiFetch } from './client'

export const getAssistant = () => apiFetch('/api/admin/assistant')
export const regenerateAssistant = () => apiFetch('/api/admin/assistant/regenerate', { method: 'POST' })
export const getPublicAssistant = (token) => apiFetch(`/api/public/assistant/${encodeURIComponent(token)}`)
