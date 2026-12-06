import { useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { deleteDocument, getDocumentLimits, listDocuments, uploadDocument } from '../api/documents'

const DOCUMENTS_KEY = ['documents']

function formatSize(bytes) {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

function formatDate(iso) {
  return new Date(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
}

const STATUS_LABEL = { uploaded: 'Queued', processing: 'Processing…', ready: 'Ready', failed: 'Failed' }

function StatusBadge({ status, error }) {
  return (
    <>
      <span className={`badge badge-${status}`}>{STATUS_LABEL[status] ?? status}</span>
      {status === 'failed' && error && <div className="badge-error">{error}</div>}
    </>
  )
}

export default function KnowledgeBase() {
  const queryClient = useQueryClient()
  const inputRef = useRef(null)
  const [dragging, setDragging] = useState(false)
  const [message, setMessage] = useState(null) // { type: 'error' | 'success', text }

  const limits = useQuery({ queryKey: [...DOCUMENTS_KEY, 'limits'], queryFn: getDocumentLimits })
  const documents = useQuery({
    queryKey: [...DOCUMENTS_KEY, 'list'],
    queryFn: listDocuments,
    // While the ingest Lambda is working, check again every 3 s; stop once everything is ready/failed.
    refetchInterval: (query) =>
      query.state.data?.some((d) => d.status === 'uploaded' || d.status === 'processing') ? 3000 : false,
  })

  const refresh = () => queryClient.invalidateQueries({ queryKey: DOCUMENTS_KEY })

  const upload = useMutation({
    mutationFn: uploadDocument,
    onSuccess: (doc) => {
      setMessage({ type: 'success', text: `Uploaded ${doc.filename} (${doc.page_count} pages).` })
      refresh()
    },
    onError: (err) => setMessage({ type: 'error', text: err.message }),
  })

  const remove = useMutation({
    mutationFn: (doc) => deleteDocument(doc.id),
    onSuccess: (_data, doc) => {
      setMessage({ type: 'success', text: `Deleted ${doc.filename}.` })
      refresh()
    },
    onError: (err) => setMessage({ type: 'error', text: err.message }),
  })

  const l = limits.data
  const atLimit = l ? l.document_count >= l.max_documents : false
  const busy = upload.isPending

  function handleFile(file) {
    setMessage(null)
    if (!file || !l) return
    const isPdf = file.type === 'application/pdf' || file.name.toLowerCase().endsWith('.pdf')
    if (!isPdf) {
      setMessage({ type: 'error', text: 'Only PDF files are supported.' })
      return
    }
    if (file.size > l.max_file_size_mb * 1024 * 1024) {
      setMessage({ type: 'error', text: `File exceeds ${l.max_file_size_mb} MB.` })
      return
    }
    upload.mutate(file)
  }

  function handleDelete(doc) {
    if (window.confirm(`Delete "${doc.filename}"? This cannot be undone.`)) {
      setMessage(null)
      remove.mutate(doc)
    }
  }

  const disabled = atLimit || busy

  return (
    <section className="kb">
      <div className="kb-header">
        <h2>Knowledge Base</h2>
        {l && (
          <span className="kb-limits">
            <strong>{l.document_count} / {l.max_documents}</strong> documents · max {l.max_pages} pages ·{' '}
            {l.max_file_size_mb} MB each
          </span>
        )}
      </div>

      <div
        className={`dropzone${dragging ? ' dragging' : ''}${disabled ? ' disabled' : ''}`}
        onDragOver={(e) => {
          e.preventDefault()
          if (!disabled) setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault()
          setDragging(false)
          if (!disabled) handleFile(e.dataTransfer.files[0])
        }}
      >
        <p className="dropzone-title">
          {atLimit ? 'Document limit reached — delete a document to upload more' : busy ? 'Uploading…' : 'Drag a PDF here'}
        </p>
        <button type="button" disabled={disabled} onClick={() => inputRef.current?.click()}>
          Choose PDF
        </button>
        <input
          ref={inputRef}
          type="file"
          accept="application/pdf,.pdf"
          hidden
          onChange={(e) => {
            handleFile(e.target.files[0])
            e.target.value = '' // allow picking the same file again
          }}
        />
      </div>

      {message && <p className={message.type === 'error' ? 'form-error' : 'form-success'}>{message.text}</p>}

      <h3 className="kb-subtitle">Documents</h3>
      {documents.isPending ? (
        <p className="muted">Loading documents…</p>
      ) : documents.isError ? (
        <p className="form-error">{documents.error.message}</p>
      ) : documents.data.length === 0 ? (
        <p className="muted">No documents yet. Upload a PDF to build your knowledge base.</p>
      ) : (
        <div className="table-wrap">
          <table className="doc-table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Pages</th>
                <th>Size</th>
                <th>Status</th>
                <th>Uploaded</th>
                <th aria-label="Actions" />
              </tr>
            </thead>
            <tbody>
              {documents.data.map((doc) => {
                const deleting = remove.isPending && remove.variables?.id === doc.id
                return (
                  <tr key={doc.id}>
                    <td className="doc-name" title={doc.filename}>{doc.filename}</td>
                    <td>{doc.page_count}</td>
                    <td>{formatSize(doc.size_bytes)}</td>
                    <td><StatusBadge status={doc.status} error={doc.error} /></td>
                    <td className="muted">{formatDate(doc.created_at)}</td>
                    <td className="doc-actions">
                      <button type="button" className="danger" disabled={deleting} onClick={() => handleDelete(doc)}>
                        {deleting ? 'Deleting…' : 'Delete'}
                      </button>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
