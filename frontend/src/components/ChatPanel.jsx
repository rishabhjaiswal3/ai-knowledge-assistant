import { useEffect, useRef, useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { askQuestion } from '../api/assistant'

const TYPE_LABEL = {
  direct: 'Direct information',
  policy: 'Policy',
  procedural: 'Procedure',
  decision: 'Multi-condition decision',
  comparison: 'Comparison',
  summary: 'Summary',
  out_of_scope: 'Out of scope',
}
const OUTCOME = {
  eligible: { label: 'Eligible', tone: 'good' },
  not_eligible: { label: 'Not eligible', tone: 'bad' },
  missing_info: { label: 'More information needed', tone: 'warn' },
  human_review: { label: 'Needs human review', tone: 'warn' },
}
const RULE = {
  met: { label: 'Met', tone: 'good', icon: '✓' },
  not_met: { label: 'Not met', tone: 'bad', icon: '✕' },
  unknown: { label: 'Missing info', tone: 'warn', icon: '?' },
}

function initials(name = '') {
  return name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join('').toUpperCase() || 'A'
}

// Inline formatting: **bold** and [1] / [1][2] / [1, 2] citation badges. No HTML is ever injected.
function Inline({ text, byIndex }) {
  const parts = text.split(/(\*\*[^*]+\*\*|\[\d+(?:\s*,\s*\d+)*\])/g)
  return parts.map((part, i) => {
    if (part.startsWith('**') && part.endsWith('**')) return <strong key={i}>{part.slice(2, -2)}</strong>
    const cite = part.match(/^\[(.+)\]$/)
    if (cite) {
      return cite[1].split(',').map((n) => {
        const ref = byIndex[Number(n.trim())]
        return (
          <sup key={`${i}-${n}`} className="cite" title={ref ? ref.reference : undefined}>{n.trim()}</sup>
        )
      })
    }
    return part
  })
}

// Light markdown: paragraphs, "- " bullets (nested by indent), "1. " numbered steps.
function AnswerText({ text, references }) {
  const byIndex = Object.fromEntries(references.map((r) => [r.index, r]))
  const blocks = []
  for (const raw of text.split('\n')) {
    const line = raw.replace(/\s+$/, '')
    if (!line.trim()) { blocks.push({ kind: 'gap' }); continue }
    const bullet = line.match(/^(\s*)[-•*]\s+(.*)$/)
    const step = line.match(/^(\s*)(\d+)[.)]\s+(.*)$/)
    if (bullet) blocks.push({ kind: 'li', ordered: false, depth: bullet[1].length >= 2 ? 1 : 0, text: bullet[2] })
    else if (step) blocks.push({ kind: 'li', ordered: true, depth: step[1].length >= 2 ? 1 : 0, text: step[3] })
    else blocks.push({ kind: 'p', text: line.trim() })
  }
  const out = []
  let list = null
  const flush = () => {
    if (list) out.push(list.ordered
      ? <ol key={out.length} className="cm-list">{list.items}</ol>
      : <ul key={out.length} className="cm-list">{list.items}</ul>)
    list = null
  }
  blocks.forEach((b, i) => {
    if (b.kind === 'li') {
      if (!list || list.ordered !== b.ordered) { flush(); list = { ordered: b.ordered, items: [] } }
      list.items.push(
        <li key={i} className={b.depth ? 'nested' : undefined}><Inline text={b.text} byIndex={byIndex} /></li>,
      )
    } else {
      flush()
      if (b.kind === 'p') out.push(<p key={i} className="cm-p"><Inline text={b.text} byIndex={byIndex} /></p>)
    }
  })
  flush()
  return <div className="cm-text">{out}</div>
}

function Sources({ references }) {
  if (!references.length) return null
  return (
    <div className="cm-sources">
      <span className="cm-sources-label">Sources</span>
      {references.map((r) => (
        <span key={r.index} className="source" title={r.snippet}>
          <span className="source-num">{r.index}</span>
          <span className="source-file">{r.filename.replace(/\.pdf$/i, '').replace(/_/g, ' ')}</span>
          <span className="source-page">p. {r.page_number}</span>
        </span>
      ))}
    </div>
  )
}

function DecisionPanel({ decision }) {
  const outcome = OUTCOME[decision.outcome] ?? { label: decision.outcome, tone: 'warn' }
  const rules = decision.decisions.filter((d) => d.type === 'boolean')
  const others = decision.decisions.filter((d) => d.type !== 'boolean')
  return (
    <div className="dp">
      <div className={`dp-outcome tone-${outcome.tone}`}>
        <span className="dp-outcome-label">Decision</span>
        <strong>{outcome.label}</strong>
        {decision.topic && <span className="dp-topic">{decision.topic}</span>}
      </div>
      <details className="dp-details">
        <summary>How this was decided</summary>
        {rules.length > 0 && (
          <>
            <div className="dp-section">
              Conditions <span className="muted">· all combined with {decision.logic === 'any' ? 'OR' : 'AND'}</span>
            </div>
            <ul className="dp-rules">
              {rules.map((d, i) => {
                const r = RULE[d.result] ?? RULE.unknown
                return (
                  <li key={i} className="dp-rule">
                    <span className={`dp-icon tone-${r.tone}`}>{r.icon}</span>
                    <div className="dp-rule-body">
                      <div className="dp-rule-name">{d.name}</div>
                      <div className="dp-rule-meta">
                        Rule <code>{d.input.rule}</code> · You{' '}
                        <code>{d.input.user_value === null ? 'not stated' : String(d.input.user_value)}</code>
                        {d.source && <> · {d.source}</>}
                      </div>
                    </div>
                    <span className={`dp-badge tone-${r.tone}`}>{r.label}</span>
                  </li>
                )
              })}
            </ul>
          </>
        )}
        <div className="dp-section">Other decisions</div>
        <ul className="dp-others">
          {others.map((d, i) => (
            <li key={i}>
              <span className="dp-kind">{d.type}</span>
              <span>{d.name}</span>
              <strong>
                {d.type === 'classification' ? TYPE_LABEL[d.result] ?? d.result : String(d.result)}
              </strong>
              {d.detail && <span className="muted"> · {d.detail}</span>}
            </li>
          ))}
        </ul>
        {decision.missing_facts?.length > 0 && (
          <p className="dp-missing">To decide, please tell us: {decision.missing_facts.join(', ').replace(/_/g, ' ')}</p>
        )}
      </details>
    </div>
  )
}

function AssistantMessage({ msg, orgName }) {
  return (
    <div className="cm-row">
      <div className="avatar avatar-bot" aria-hidden>{initials(orgName)}</div>
      {msg.error ? (
        <div className="cm cm-bot cm-error">{msg.error}</div>
      ) : (
        <div className={`cm cm-bot status-${msg.data.status}`}>
          {msg.data.status === 'no_answer' && <div className="cm-flag">Not found in the documents</div>}
          {msg.data.status === 'human_review' && <div className="cm-flag flag-warn">Flagged for human review</div>}
          <AnswerText text={msg.data.answer} references={msg.data.references} />
          {msg.data.decision && <DecisionPanel decision={msg.data.decision} />}
          <Sources references={msg.data.references} />
          {msg.data.question_type && msg.data.question_type !== 'small_talk' && msg.data.status !== 'no_answer' && (
            <div className="cm-type">{TYPE_LABEL[msg.data.question_type] ?? msg.data.question_type}</div>
          )}
        </div>
      )}
    </div>
  )
}

/** The chat used by the public page, the embedded iframe and the dashboard preview drawer. */
export default function ChatPanel({ token, orgName, onClose, onBack, variant = 'page' }) {
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const endRef = useRef(null)
  const inputRef = useRef(null)

  const ask = useMutation({
    mutationFn: (question) => askQuestion(token, question),
    onSuccess: (data) => setMessages((m) => [...m, { role: 'assistant', data }]),
    onError: (err) =>
      setMessages((m) => [
        ...m,
        { role: 'assistant', error: err.status === 401 ? 'This assistant link is no longer valid.' : err.message },
      ]),
  })

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [messages, ask.isPending])

  useEffect(() => {
    const el = inputRef.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${Math.min(el.scrollHeight, 140)}px`
  }, [input])

  function send() {
    const question = input.trim()
    if (!question || ask.isPending) return
    setMessages((m) => [...m, { role: 'user', text: question }])
    setInput('')
    ask.mutate(question) // each question is answered on its own (no conversation memory)
  }

  return (
    <div className={`chat chat-${variant}`}>
      <header className="chat-head">
        {onBack && (
          <button type="button" className="back-btn" onClick={onBack} aria-label="Back to dashboard">← Dashboard</button>
        )}
        <div className="avatar avatar-lg" aria-hidden>{initials(orgName)}</div>
        <div className="chat-head-text">
          <div className="chat-head-title">{orgName}</div>
          <div className="chat-head-sub"><span className="dot" /> Answers only from {orgName}'s documents</div>
        </div>
        {messages.length > 0 && (
          <button type="button" className="ghost" onClick={() => setMessages([])} title="Start a new conversation">
            New chat
          </button>
        )}
        {onClose && (
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close assistant">✕</button>
        )}
      </header>

      <main className="chat-body">
        {messages.length === 0 && (
          <div className="chat-welcome">
            <div className="avatar avatar-xl" aria-hidden>{initials(orgName)}</div>
            <h2>How can we help?</h2>
            <p>Ask anything covered by {orgName}'s documents. Every answer shows the document and page it comes from.</p>
            <p className="memory-note">ℹ️ The assistant doesn't remember your previous messages — please ask each question in full.</p>
          </div>
        )}
        {messages.map((m, i) =>
          m.role === 'user' ? (
            <div key={i} className="cm-row cm-row-user">
              <div className="cm cm-user">{m.text}</div>
            </div>
          ) : (
            <AssistantMessage key={i} msg={m} orgName={orgName} />
          ),
        )}
        {ask.isPending && (
          <div className="cm-row">
            <div className="avatar avatar-bot" aria-hidden>{initials(orgName)}</div>
            <div className="cm cm-bot cm-typing" aria-label="Assistant is typing">
              <span /><span /><span />
            </div>
          </div>
        )}
        <div ref={endRef} />
      </main>

      <form
        className="chat-compose"
        onSubmit={(e) => {
          e.preventDefault()
          send()
        }}
      >
        <textarea
          ref={inputRef}
          rows={1}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault()
              send()
            }
          }}
          placeholder={`Message ${orgName}…`}
          maxLength={1000}
          aria-label="Your question"
          autoFocus
        />
        <button type="submit" className="send-btn" disabled={ask.isPending || !input.trim()} aria-label="Send">
          ➤
        </button>
      </form>
      <div className="chat-foot">Each question is answered on its own (no memory of earlier messages) · Enter to send · Shift + Enter for a new line</div>
    </div>
  )
}
