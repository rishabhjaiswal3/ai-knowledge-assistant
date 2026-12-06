# Architecture

```mermaid
flowchart LR
  subgraph Browser
    D[Admin dashboard<br/>React]
    V[Visitor chat /a/:token<br/>or embedded iframe / embed.js]
  end

  subgraph API["FastAPI backend"]
    AUTH[Auth<br/>httpOnly JWT cookie]
    DOCS[Documents<br/>upload · list · delete]
    ASK[Ask pipeline]
  end

  subgraph AWS
    S3[(S3 private bucket<br/>orgs/&lt;org&gt;/&lt;doc&gt;.pdf)]
    L[Ingest Lambda<br/>extract · chunk · embed]
    BR[Bedrock<br/>Titan embeddings · Nova 2 Lite LLM]
    SM[Secrets Manager]
    CW[CloudWatch logs]
  end

  PG[(Neon Postgres + pgvector<br/>orgs · users · documents · chunks<br/>assistants · questions)]

  D -->|cookie| AUTH
  D --> DOCS
  DOCS -->|validated PDF| S3
  S3 -->|ObjectCreated| L
  L --> BR
  L -->|chunks + vectors| PG
  L --> CW
  SM --> L
  V -->|token + question| ASK
  ASK --> BR
  ASK -->|org-filtered search| PG
  DOCS --> PG
  AUTH --> PG
```

## Ingestion (when a PDF is uploaded)

```mermaid
flowchart LR
  U[Upload] --> V[FastAPI validates<br/>count · size · real PDF · pages]
  V --> S[S3 orgs/org_id/doc_id.pdf]
  S -->|trigger| L[Lambda]
  L --> X[Extract text per page<br/>PyMuPDF]
  X --> C[Chunk ~2000 chars, 300 overlap<br/>never crosses a page]
  C --> E[Titan embeddings<br/>1024-d]
  E --> P[(chunks table<br/>org_id · page · text · vector)]
  P --> R[documents.status = ready]
```

## Answering a question

```mermaid
flowchart TD
  Q[Visitor question + assistant token] --> T[Token → org_id<br/>only trusted tenant source]
  T --> G[Validate question · rate limits]
  G --> E[Titan embedding of the question]
  E --> S[Semantic search: top 5 chunks<br/>pgvector cosine, WHERE org_id = …]
  S --> L[LLM answers only from those 5 chunks<br/>structured output: answer + citations]
  L --> V[Citations verified in code<br/>→ “File.pdf — Page N”]
  V --> LOG[(questions log)]
  V --> A[Answer + sources to the visitor]
```
