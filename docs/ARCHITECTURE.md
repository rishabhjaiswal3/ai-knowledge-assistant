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
    BR[Bedrock<br/>Titan embeddings · Claude Haiku 4.5]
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

## Ask pipeline (where the LLM is used vs System 1)

```mermaid
flowchart TD
  Q[Visitor question + assistant token] --> T[Token → org_id<br/><i>plain code</i>]
  T --> E[Titan embedding<br/><i>once per question</i>]
  E --> C[Question classifier<br/><b>System 1</b>: logistic regression]
  E --> R[Hybrid retrieval<br/>pgvector + full-text, RRF<br/><i>always WHERE org_id</i>]
  R --> G{Relevance gate<br/><i>plain code</i>}
  G -->|not relevant| N[“Not in the knowledge base”<br/>no LLM call]
  C -->|direct / policy / procedural / comparison| A[Claude: answer only from chunks<br/><b>LLM</b>]
  C -->|decision| DE[Claude: decompose → strict JSON<br/>rules + user facts + sources<br/><b>LLM</b>, Pydantic-validated]
  DE --> P[Parallel decisions — <b>System 1</b>]
  P --> B[Boolean: each rule met?<br/>typed evaluator]
  P --> CH[Choice: which policy applies?]
  B --> S[Score: 0–1 support]
  B & CH & S --> CO[Combiner — <i>plain code</i><br/>eligible / not eligible /<br/>missing info / human review]
  CO --> X[Claude explains the decision<br/><b>LLM</b>, cannot change it]
  A & X --> V[Verify citations in code<br/>→ answer + “File.pdf — Page N”]
  V --> LOG[(questions log)]
```
