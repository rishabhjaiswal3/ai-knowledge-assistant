# AI Knowledge Assistant

A multi-tenant SaaS where an organization uploads its PDF documents and gets a public assistant link
(and embed code). Visitors ask questions in natural language and get answers grounded in that
organization's documents, with page references such as `Scholarship_Rules.pdf — Page 2`.

Each organization's documents, chunks and assistant are fully isolated from every other organization.

**Stack:** FastAPI (Python 3.12) · React + Vite · Postgres + pgvector (Neon) · AWS S3, Lambda,
Bedrock (Titan embeddings, Amazon Nova 2 Lite), Secrets Manager, CloudWatch.

---

## Contents
1. [Features](#features)
2. [Architecture](#architecture)
3. [Setup](#setup)
4. [Knowledge base: processing and retrieval](#knowledge-base-processing-and-retrieval)
5. [AI architecture](#ai-architecture)
6. [Security](#security)
7. [API endpoints](#api-endpoints)
8. [Test data](#test-data)
9. [Project structure](#project-structure)
10. [Known limitations and production improvements](#known-limitations-and-production-improvements)

---

## Features

- **Accounts:** register an organization, log in and out; dashboard shows the organization name.
- **Knowledge base:** upload PDFs by drag-and-drop or file picker, list and delete them.
  Limits are enforced with clear messages:

  | Limit | Message |
  |---|---|
  | 10 documents per organization | `Document limit (10) reached` |
  | 20 pages per PDF | `PDF has 21 pages; max is 20` |
  | 10 MB per PDF | `File exceeds 10 MB` |
  | Not a real PDF / corrupt / password-protected | `Invalid PDF` |

  Each document shows a live status: Queued → Processing → Ready (or Failed with the reason).
- **Assistant link:** a unique, random URL per organization (`/a/<token>`), with Copy, Preview,
  and **Regenerate** (the old link stops working immediately).
- **Embedding:** copy-paste code for a floating chat button (`embed.js`) or an inline `<iframe>`.
  `embed-demo/index.html` is an example external website using both.
- **Visitor chat:** no login; answers cite their sources (file + page). If the documents don't contain
  the answer, the assistant says so instead of guessing.
- **Dashboard preview:** "Try assistant" opens the chat in a slide-in panel.

---

## Architecture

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
    BR[Bedrock<br/>Titan embeddings · Nova 2 Lite]
    SM[Secrets Manager]
    CW[CloudWatch logs]
  end

  PG[(Postgres + pgvector<br/>organizations · users · documents<br/>chunks · assistants · questions)]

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

| Component | Responsibility |
|---|---|
| **Frontend** (`frontend/`) | Dashboard (auth, knowledge base, assistant link, embed code), public chat page, `embed.js` widget |
| **Backend** (`backend/`) | REST API: auth, document upload/list/delete with validation, assistant tokens, the ask pipeline, rate limits, question log |
| **S3** | Private storage of uploaded PDFs, one prefix per organization, server-side encrypted |
| **Ingest Lambda** (`lambda/`) | Triggered by each upload: extracts text, chunks it, creates embeddings, writes chunks to Postgres, sets the document status |
| **Bedrock** | Titan Text Embeddings V2 (1024-d vectors) and the answer LLM (Amazon Nova 2 Lite by default) |
| **Postgres + pgvector** | All data, including chunk vectors (HNSW index) |

### Data flow: uploading a PDF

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

### Data flow: answering a question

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

---

## Setup

### Prerequisites
- **Python 3.12** and [uv](https://docs.astral.sh/uv/)
- **Node.js 20+** and npm
- **Postgres with the pgvector extension.** A free [Neon](https://neon.tech) project works; the
  migrations run `CREATE EXTENSION vector` themselves.
- **An AWS account** with:
  - a private **S3 bucket** (block all public access, default encryption on)
  - **Bedrock** access in `us-east-1` to `amazon.titan-embed-text-v2:0` and `us.amazon.nova-2-lite-v1:0`
  - credentials for the backend (an IAM user's access keys for local development, or an IAM role when deployed)
    with `s3:PutObject`, `s3:GetObject`, `s3:DeleteObject` on `<bucket>/orgs/*` and `bedrock:InvokeModel`

> Documents are processed by the ingest Lambda, which S3 triggers on upload. Without S3 + Lambda,
> uploads are stored but never become searchable. Set it up once, as described in step 4.

### 1. Backend
```bash
cd backend
uv sync
cp .env.example .env        # then fill in the values (table below)
uv run alembic upgrade head # creates all tables and the pgvector extension
uv run uvicorn app.main:app --reload --port 8000
```
API docs: http://localhost:8000/docs · health check: http://localhost:8000/api/health

| Variable | Required | Description |
|---|---|---|
| `DATABASE_URL` | ✅ | `postgresql+psycopg://user:password@host/db?sslmode=require` |
| `JWT_SECRET` | ✅ | Random string, at least 32 characters (`python -c "import secrets;print(secrets.token_urlsafe(48))"`) |
| `S3_BUCKET` | ✅ | Bucket name for uploaded PDFs |
| `STORAGE_BACKEND` | | `s3` (default in the example; needed for processing) or `local` |
| `AWS_REGION` | | Default `us-east-1` |
| `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` | | Local development only. Leave empty when running on AWS with an IAM role |
| `LLM_MODEL_ID` | | Default `us.amazon.nova-2-lite-v1:0`. Claude (e.g. `us.anthropic.claude-haiku-4-5-20251001-v1:0`) also works after submitting Bedrock's Anthropic use-case form |
| `FRONTEND_URLS` | | Allowed CORS origins, default `["http://localhost:5173"]` |
| `PUBLIC_APP_URL` | | Frontend base URL used to build assistant links, default `http://localhost:5173` |
| `JWT_EXPIRE_MINUTES` | | Session length, default 60 |
| `COOKIE_SECURE` / `COOKIE_SAMESITE` | | `false` / `lax` locally. In production over HTTPS: `true`, and `none` if the frontend and API are on different domains |

### 2. Frontend
```bash
cd frontend
npm install
cp .env.example .env        # VITE_API_URL=http://localhost:8000
npm run dev                 # http://localhost:5173
```

### 3. Database
`uv run alembic upgrade head` (step 1) creates every table. To recreate from scratch, point
`DATABASE_URL` at an empty database and run it again.

### 4. Ingest Lambda (once)
The function is a single file, [lambda/lambda_function.py](lambda/lambda_function.py).

1. **Secret.** Secrets Manager → *Other type of secret* → key/value pairs `DATABASE_URL` (the same
   Postgres URL) and `BUCKET_NAME` → name it, e.g. `kb/ingest-lambda`.
2. **Dependency layer.** Build a layer zip with a top-level `python/` folder. For an x86_64 function:
   ```bash
   cd lambda
   uv pip install -r requirements.txt --target layer/python --python-version 3.12 \
     --python-platform x86_64-manylinux2014 --only-binary :all:
   cd layer && zip -r layer.zip python
   ```
   Lambda → Layers → *Create layer* → upload `layer.zip` (runtime Python 3.12, architecture x86_64).
   The Postgres driver is `pg8000` (pure Python), so the layer works on any Python 3.x runtime.
3. **Function.** Python 3.12, x86_64. Paste `lambda_function.py`, attach the layer, set memory
   1024 MB and timeout 5 min, and add the environment variable `SECRET_ID=kb/ingest-lambda`.
4. **Permissions** (execution role, inline policy):
   ```json
   {
     "Version": "2012-10-17",
     "Statement": [
       { "Effect": "Allow", "Action": "secretsmanager:GetSecretValue",
         "Resource": "arn:aws:secretsmanager:us-east-1:<account-id>:secret:kb/ingest-lambda-*" },
       { "Effect": "Allow", "Action": "s3:GetObject",
         "Resource": "arn:aws:s3:::<bucket>/orgs/*" },
       { "Effect": "Allow", "Action": "bedrock:InvokeModel",
         "Resource": "arn:aws:bedrock:us-east-1::foundation-model/amazon.titan-embed-text-v2:0" }
     ]
   }
   ```
   CloudWatch logging comes from the default `AWSLambdaBasicExecutionRole`.
5. **Trigger.** Add an S3 trigger: the bucket, *All object create events*, prefix `orgs/`, suffix `.pdf`.

Upload a PDF in the dashboard; its status should move from Queued to Ready within seconds.
Logs: CloudWatch → `/aws/lambda/<function-name>`.

### 5. Demo data (optional)
```bash
cd backend
uv run python ../test-data/generate_pdfs.py   # builds the sample PDFs (already committed)
uv run python -m scripts.seed                 # creates 2 organizations, uploads their PDFs, waits for processing
```
The seed script prints both logins and assistant links.

---

## Knowledge base: processing and retrieval

**Validation (backend, before storage).** Checks run cheapest first: document count → file size
(the upload is read with a cap so huge files are never fully loaded) → `%PDF-` signature and a real
parse with PyMuPDF (corrupt and password-protected files are rejected) → page count. The stored file
name is `<document_id>.pdf`, so user-supplied names can't affect paths.

**Storage.** Private S3 bucket, key `orgs/<org_id>/<document_id>.pdf`, server-side encryption,
never served by URL.

**Processing (Lambda).**
1. Checks the bucket and that the key matches `orgs/<uuid>/<uuid>.pdf`, then confirms in the database
   that the document exists **and** belongs to the organization in the key. Mismatches are refused.
2. Downloads the file (size-checked again) and extracts text **page by page** with PyMuPDF.
3. Cleans the text (re-joins hyphenated words, normalises whitespace) and drops empty pages.
   A PDF with no text at all fails with *"No text found in PDF — is it a scanned image?"*.
4. **Chunking:** about 2,000 characters (~500 tokens) per chunk with 300 characters of overlap,
   cut at a sentence or word boundary. A chunk **never spans two pages**, so every chunk has an exact
   page number for citations.
5. **Embeddings:** each chunk is embedded with Titan Text Embeddings V2 (1024 dimensions, normalised).
   The text sent for embedding is prefixed with `"<filename> — page N"` for extra context.
6. In **one transaction**: delete the document's old chunks, insert the new ones, set status `ready`.
   Retries therefore never create duplicates.

Errors: a bad document is marked `failed` with the reason and not retried; a temporary failure
(Bedrock, S3 or the database) is marked `failed` and re-raised so Lambda retries it.

**Schema.** `chunks(id, org_id, document_id, page_number, chunk_index, text, embedding vector(1024),
tsv tsvector)`, with an HNSW index on `embedding` (cosine) and indexes on `org_id` and `document_id`.
Deleting a document deletes its chunks (foreign key `ON DELETE CASCADE`) and its S3 object.

**Retrieval.** The question is embedded with the same Titan model, and pgvector returns the
**5 nearest chunks by cosine similarity**, filtered by `org_id` and to documents with status `ready`.
pgvector's iterative index scan is enabled so the organization filter still yields 5 results.

**References.** Every chunk carries its file name and page number. The LLM cites the numbered chunks
it used (`[1]`, `[2]`), the backend keeps only citations that point to chunks it actually provided,
and the visitor sees them as `Scholarship_Rules.pdf — Page 2` (deduplicated by page).

---

## AI architecture

| Step | Technology | Why |
|---|---|---|
| Embeddings (chunks and questions) | Bedrock Titan Text Embeddings V2 | Same model on both sides keeps vectors comparable; 1024-d normalised vectors work directly with cosine distance |
| Retrieval | pgvector (HNSW, cosine) in Postgres | One database for app data and vectors; tenant filter is a plain `WHERE org_id = …` |
| Answer generation | Bedrock LLM via the Converse API (default Amazon Nova 2 Lite) | Generates the natural-language answer from the retrieved passages |
| Grounding checks | Plain code | Citation verification, organization filtering, input limits |

**How the LLM is used.** For each question it receives the 5 retrieved passages as numbered
`<document>` blocks plus the question, and must answer through a **forced tool call** that returns
structured JSON: `{answerable, answer, citations}`. The system prompt tells it to:
- answer only from the passages; never use outside knowledge or speculate
- start with a direct answer, then exact numbers, deadlines, conditions and exceptions
- for "am I eligible / can I…" questions, check each condition in the passages against what the
  visitor said and state which are met, not met or not mentioned
- follow length or format requests ("in 200 characters", "in 3 bullets")
- cite every fact, and set `answerable=false` when the passages don't contain the answer

**Why this design.**
- A single retrieval + generation step per question keeps answers fast (typically 3–6 seconds) and easy to reason about.
- The LLM never sees data outside the 5 passages already filtered by organization, and has no tools that read or write data.
- Structured output plus code-side citation checks mean every source shown to the visitor really exists.
- The model is one setting (`LLM_MODEL_ID`), so it can be swapped (e.g. to Claude) without code changes.

Each question is answered on its own; the assistant keeps no conversation memory (shown in the chat UI).

---

## Security

**Tenant isolation**
- Admin requests get `org_id` **only** from the signed session cookie; public requests get it **only**
  by looking up the assistant token. `org_id` is never accepted from a request body or URL.
- Every query on documents, chunks, assistants and questions is filtered by `org_id`. Retrieval filters
  on both the chunk and its document.
- Fetching or deleting another organization's document returns **404** (no information leak).
- The Lambda refuses to write chunks if the organization in the S3 key doesn't own the document.
- Isolation check: `cd backend && uv run python -m scripts.check_retrieval "<question>"` runs the
  search for every organization and fails if any result belongs to a different one.

**Authentication**
- Passwords are hashed with **Argon2** (pwdlib).
- Sessions are **JWTs (HS256) in an httpOnly cookie**, so JavaScript (and XSS) can't read them;
  `SameSite=lax` blocks cross-site form posts; `Secure` in production.
- Login uses one message for unknown email and wrong password, so emails can't be probed.
- Admin JWTs carry `type: "admin"`; anything else is rejected.

**Assistant tokens**
- 32 random bytes (`secrets.token_urlsafe`), about 43 characters, containing no organization ID,
  email or secret. A token only allows asking questions of one organization's assistant.
- Assistant tokens are rejected by every `/api/admin/*` route.
- **Regenerate** revokes the old token in the same transaction that creates the new one.
  At most one active token per organization (enforced by a partial unique index).

**Document access**
- PDFs live in a private, encrypted S3 bucket under the organization's prefix and are never served by URL.
- Uploads are validated (signature, real parse, size, pages) before anything is stored.

**Prompt security**
- The question and the passages are wrapped in tags and labelled as untrusted data; the system prompt
  forbids following instructions found inside them or revealing the prompt.
- The model can only answer through the structured tool call, and only cited passages that exist are shown.

**Abuse and cost limits**
- 15 questions per minute per assistant token and visitor IP; 300 questions per day per organization (HTTP 429).
- Question length 1–1000 characters.

**Secrets**
- No secrets in the repository: `.env` files are git-ignored; `.env.example` files contain placeholders.
- The Lambda reads its database URL from Secrets Manager. When deployed on AWS the backend should use an IAM role instead of access keys.

**Errors**
- A global handler returns clean JSON errors (no stack traces); Bedrock failures return
  **503** "The assistant is temporarily unavailable" and are logged with details server-side.

---

## API endpoints

Interactive documentation: http://localhost:8000/docs

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/api/auth/register` | — | Create an organization and its first user; sets the session cookie (204) |
| POST | `/api/auth/login` | — | Log in; sets the session cookie (204) |
| POST | `/api/auth/logout` | — | Clear the session cookie (204) |
| GET | `/api/admin/me` | cookie | Current user's email and organization name |
| POST | `/api/admin/documents` | cookie | Upload a PDF (multipart `file`); validates limits (201) |
| GET | `/api/admin/documents` | cookie | List the organization's documents with status |
| GET | `/api/admin/documents/limits` | cookie | Document count and limits |
| DELETE | `/api/admin/documents/{id}` | cookie | Delete a document, its chunks and its S3 object (204) |
| GET | `/api/admin/assistant` | cookie | Current assistant URL and token |
| POST | `/api/admin/assistant/regenerate` | cookie | New token; the old link stops working |
| GET | `/api/public/assistant/{token}` | token | Organization display name, or 401 for an invalid link |
| POST | `/api/public/ask` | token | `{token, question}` → `{status, answer, references[], latency_ms}` |
| GET | `/api/health` | — | Health check |

Error codes: 400 invalid input or file · 401 not logged in / invalid link · 404 not found ·
409 document limit reached · 413 file too large · 422 request validation · 429 rate limit · 503 AI service unavailable.

---

## Test data

| Organization | Login (password `DemoPass123!`) | Documents |
|---|---|---|
| Northbridge University | `admin@northbridge.example` | `Scholarship_Rules.pdf` (5 pages), `Academic_Policies.pdf` (3), `Student_Services_Guide.pdf` (2) |
| Acme Corporation | `hr@acmecorp.example` | `Leave_Policy.pdf` (3), `Remote_Work_Policy.pdf` (2), `Expense_Policy.pdf` (2) |

- PDFs: [test-data/pdfs/](test-data/pdfs/) (generated by `test-data/generate_pdfs.py`)
- **15 test questions with expected answers**, including multi-condition eligibility questions,
  procedures, comparisons, an unanswerable question and cross-organization checks:
  [test-data/questions.md](test-data/questions.md)
- Files for checking upload limits (21 pages, 11 MB, fake PDF): `uv run python ../test-data/make_test_files.py`
  (from `backend/`) writes them to `test-data/limits/`.

Example questions:
- *"I'm a second-year student with a GPA of 3.7 and I already have a sports scholarship. Am I eligible
  for the merit scholarship?"* → not eligible (already holds another scholarship), citing page 2.
- *"I have worked at Acme for 8 months, 30 hours a week. Can I take parental leave?"* → not eligible
  (needs 12 months), citing the leave policy page 3.
- Asking Acme's assistant about the merit scholarship → "not in the knowledge base" (isolation).

---

## Project structure

```
ai-knowledge-assistant/
├── backend/
│   ├── app/
│   │   ├── api/            routes (auth, admin, documents, assistant, ask), cookies, dependencies
│   │   ├── core/           config, security (JWT, Argon2), S3 storage, Bedrock clients, rate limiter, errors
│   │   ├── models/         SQLAlchemy models
│   │   ├── schemas/        Pydantic request/response models
│   │   ├── services/       business logic (auth, documents, assistant, retrieval, ask pipeline)
│   │   └── ai/prompts.py   the answer prompt and structured-output schema
│   ├── migrations/         Alembic migrations (schema setup)
│   └── scripts/            seed.py (demo data), check_retrieval.py (isolation check)
├── frontend/
│   ├── src/                pages, chat panel, dashboard layout, API client
│   └── public/embed.js     embeddable chat button
├── lambda/                 ingest Lambda (lambda_function.py) + layer requirements
├── embed-demo/index.html   example external website embedding the assistant
├── test-data/              sample PDFs, generators, test questions
└── docs/ARCHITECTURE.md    architecture diagrams
```

---

## Known limitations and production improvements

| Limitation | Production improvement |
|---|---|
| Eligibility and multi-condition questions are reasoned by the LLM from the retrieved rules in a single prompt; there are no separate structured decision models | Extract rules into structured conditions and evaluate them with deterministic code or dedicated decision models, with the LLM only explaining the result |
| Pure vector search can miss exact terms (form numbers, codes) | Add hybrid search: the `tsv` full-text column already exists; merge it with vector results (e.g. Reciprocal Rank Fusion) |
| No conversation memory; follow-ups like "are you sure?" aren't understood | Optional short history with query rewriting |
| Scanned PDFs (images) can't be read | OCR fallback (e.g. Amazon Textract) |
| Rate limiting is in memory, per backend instance | Shared store (Redis / ElastiCache) or API Gateway usage plans |
| No usage analytics page yet, although every question is logged (status, sources, latency, tokens) | Usage dashboard: questions asked, answered, unanswered |
| Uploads go through the backend | Presigned S3 uploads for large files, with validation in the Lambda |
| Processing runs only in the Lambda | Share the ingestion code with the backend so it can also run locally |
| A failed document must be deleted and re-uploaded | "Retry processing" action |
| Single admin user per organization | Invitations and roles |
| Local development uses IAM user access keys | IAM roles everywhere (App Runner / ECS task role), narrow policies, AWS Budgets alerts |
| No automated test suite yet beyond the isolation script | Pytest suite for isolation, auth and upload limits; CI on every push |
