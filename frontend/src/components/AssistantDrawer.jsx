import { useEffect } from 'react'
import { useQuery } from '@tanstack/react-query'
import { getAssistant } from '../api/assistant'
import { useAuth } from '../auth/AuthContext'
import ChatPanel from './ChatPanel'

/** Slide-in preview of the organization's assistant (right side, ~80% width). */
export default function AssistantDrawer({ open, onClose }) {
  const { me } = useAuth()
  const assistant = useQuery({ queryKey: ['assistant'], queryFn: getAssistant, enabled: open })

  useEffect(() => {
    if (!open) return
    const onKey = (e) => e.key === 'Escape' && onClose()
    document.addEventListener('keydown', onKey)
    document.body.style.overflow = 'hidden'
    return () => {
      document.removeEventListener('keydown', onKey)
      document.body.style.overflow = ''
    }
  }, [open, onClose])

  const token = assistant.data?.url.split('/').pop()

  return (
    <div className={`drawer-root${open ? ' open' : ''}`} aria-hidden={!open}>
      <div className="drawer-backdrop" onClick={onClose} />
      <aside className="drawer" role="dialog" aria-modal="true" aria-label="Assistant preview">
        {open && token && <ChatPanel token={token} orgName={me.org_name} onClose={onClose} variant="drawer" />}
        {open && !token && (
          <div className="drawer-loading">
            {assistant.isError ? assistant.error.message : 'Loading assistant…'}
            <button type="button" className="icon-btn" onClick={onClose} aria-label="Close">✕</button>
          </div>
        )}
      </aside>
    </div>
  )
}
