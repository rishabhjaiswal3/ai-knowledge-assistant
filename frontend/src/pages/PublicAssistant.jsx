import { useParams } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import { getPublicAssistant } from '../api/assistant'

// Public page for visitors: /a/:token (no login). The chat itself arrives in Feature 7.
export default function PublicAssistant() {
  const { token } = useParams()
  const info = useQuery({
    queryKey: ['public-assistant', token],
    queryFn: () => getPublicAssistant(token),
    retry: false,
  })

  if (info.isPending) {
    return <div className="public-page"><p className="muted">Loading assistant…</p></div>
  }

  if (info.isError) {
    const invalid = info.error.status === 401 || info.error.status === 404
    return (
      <div className="public-page">
        <div className="public-card">
          <h1>{invalid ? 'Invalid link' : 'Something went wrong'}</h1>
          <p className="muted">
            {invalid
              ? 'This assistant link is invalid or has been replaced. Please ask the organization for the current link.'
              : info.error.message}
          </p>
        </div>
      </div>
    )
  }

  return (
    <div className="public-page">
      <div className="public-card">
        <p className="muted small">Knowledge assistant</p>
        <h1>{info.data.org_name}</h1>
        <p className="muted">Ask questions about {info.data.org_name}'s documents. Chat is coming soon.</p>
      </div>
    </div>
  )
}
