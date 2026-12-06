import { apiFetch } from './client'

export const listDocuments = () => apiFetch('/api/admin/documents')

export const getDocumentLimits = () => apiFetch('/api/admin/documents/limits')

export function uploadDocument(file) {
  const form = new FormData()
  form.append('file', file)
  return apiFetch('/api/admin/documents', { method: 'POST', body: form })
}

export const deleteDocument = (id) => apiFetch(`/api/admin/documents/${id}`, { method: 'DELETE' })
