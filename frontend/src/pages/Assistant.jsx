import { useState } from 'react'
import { Link, useOutletContext } from 'react-router'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { getAssistant, regenerateAssistant } from '../api/assistant'

const ASSISTANT_KEY = ['assistant']

function embedSnippets(url) {
  const { origin, pathname } = new URL(url)
  const token = pathname.split('/').pop()
  return {
    script: `<script src="${origin}/embed.js" data-token="${token}" async></script>`,
    iframe: `<iframe src="${url}?embed=1" title="Knowledge assistant" width="400" height="600" style="border:1px solid #dde1e7;border-radius:12px"></iframe>`,
  }
}

function CodeBlock({ label, code }) {
  return (
    <div className="code-block">
      <div className="code-head">
        <span className="card-label">{label}</span>
        <CopyButton text={code} />
      </div>
      <pre><code>{code}</code></pre>
    </div>
  )
}

function CopyButton({ text }) {
  const [copied, setCopied] = useState(false)
  async function copy() {
    try {
      await navigator.clipboard.writeText(text)
      setCopied(true)
      setTimeout(() => setCopied(false), 1500)
    } catch {
      window.prompt('Copy this link:', text) // clipboard blocked (e.g. non-HTTPS)
    }
  }
  return (
    <button type="button" className="secondary" onClick={copy}>
      {copied ? 'Copied ✓' : 'Copy'}
    </button>
  )
}

export default function Assistant() {
  const queryClient = useQueryClient()
  const { openAssistant } = useOutletContext()
  const [message, setMessage] = useState(null)
  const assistant = useQuery({ queryKey: ASSISTANT_KEY, queryFn: getAssistant })

  const regenerate = useMutation({
    mutationFn: regenerateAssistant,
    onSuccess: (data) => {
      queryClient.setQueryData(ASSISTANT_KEY, data)
      setMessage({ type: 'success', text: 'New link created. The old link no longer works.' })
    },
    onError: (err) => setMessage({ type: 'error', text: err.message }),
  })

  function handleRegenerate() {
    const ok = window.confirm(
      'Regenerate the assistant link?\n\nThe current link and any website embedding it will stop working immediately.',
    )
    if (ok) {
      setMessage(null)
      regenerate.mutate()
    }
  }

  return (
    <section className="assistant-page">
      <h2>Assistant</h2>
      <p className="muted">
        Share this link with visitors. They can ask questions about your knowledge base without logging in.
      </p>

      {assistant.isPending ? (
        <p className="muted">Loading…</p>
      ) : assistant.isError ? (
        <p className="form-error">{assistant.error.message}</p>
      ) : (
        <div className="card">
          <label className="card-label" htmlFor="assistant-url">Assistant URL</label>
          <div className="url-row">
            <input id="assistant-url" readOnly value={assistant.data.url} onFocus={(e) => e.target.select()} />
            <CopyButton text={assistant.data.url} />
            <button type="button" onClick={openAssistant}>Preview</button>
            <Link className="button-link" to={`${new URL(assistant.data.url).pathname}?from=dashboard`}>
              Open full page
            </Link>
          </div>
          <p className="muted small">
            Created {new Date(assistant.data.created_at).toLocaleString()}. The link contains a random token only —
            no account details.
          </p>

          <h3 className="embed-title">Embed on your website</h3>
          <p className="muted small">Paste one of these into any web page. Regenerating the link updates these codes — replace the old one.</p>
          <CodeBlock label="Chat button (recommended)" code={embedSnippets(assistant.data.url).script} />
          <CodeBlock label="Inline iframe" code={embedSnippets(assistant.data.url).iframe} />

          <div className="danger-zone">
            <div>
              <strong>Regenerate link</strong>
              <p className="muted small">Use this if the link was shared somewhere it shouldn't be.</p>
            </div>
            <button type="button" className="danger" disabled={regenerate.isPending} onClick={handleRegenerate}>
              {regenerate.isPending ? 'Regenerating…' : 'Regenerate'}
            </button>
          </div>
        </div>
      )}

      {message && <p className={message.type === 'error' ? 'form-error' : 'form-success'}>{message.text}</p>}
    </section>
  )
}
