import { useNavigate, useParams, useSearchParams } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import { getPublicAssistant } from '../api/assistant'
import ChatPanel from '../components/ChatPanel'

// Public page for visitors (no login): /a/:token — also used inside the embed iframe (?embed=1).
export default function PublicAssistant() {
  const { token } = useParams()
  const [params] = useSearchParams()
  const embedded = params.get('embed') === '1'
  const fromDashboard = params.get('from') === 'dashboard' // admins previewing their own assistant
  const navigate = useNavigate()
  const onBack = fromDashboard && !embedded ? () => navigate('/dashboard/assistant') : undefined
  const info = useQuery({
    queryKey: ['public-assistant', token],
    queryFn: () => getPublicAssistant(token),
    retry: false,
  })

  if (info.isPending) {
    return <div className="public-page"><div className="spinner" aria-label="Loading" /></div>
  }

  if (info.isError) {
    const invalid = info.error.status === 401 || info.error.status === 404
    return (
      <div className="public-page">
        <div className="public-card">
          <div className="public-icon" aria-hidden>{invalid ? '🔒' : '⚠️'}</div>
          <h1>{invalid ? 'This link is no longer valid' : 'Something went wrong'}</h1>
          {onBack && <button type="button" className="secondary" onClick={onBack}>← Back to dashboard</button>}
          <p className="muted">
            {invalid
              ? 'The assistant link is invalid or has been replaced. Please ask the organization for its current link.'
              : info.error.message}
          </p>
        </div>
      </div>
    )
  }

  return (
    <div className={`public-chat${embedded ? ' embedded' : ''}`}>
      <ChatPanel token={token} orgName={info.data.org_name} variant={embedded ? 'embed' : 'page'} onBack={onBack} />
    </div>
  )
}
