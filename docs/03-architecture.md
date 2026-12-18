# 03. Architecture

## 1. System overview

```mermaid
flowchart LR
    subgraph Browser
        UI[Next.js pages<br/>React + Tailwind + shadcn/ui]
    end
    subgraph Frontend["Next.js server (port 3000)"]
        SSR[Server components<br/>forward the session cookie]
        PX[proxy.ts<br/>redirects to /login when there is no cookie]
    end
    subgraph Backend["FastAPI (port 8000)"]
        API[Routers /api/*]
        SVC[Services<br/>business rules]
        REPO[Repositories<br/>SQL]
        AI[AI layer<br/>embeddings, RAG, optional LLM]
    end
    subgraph DB["PostgreSQL 17 + pgvector (port 5433)"]
        T[(27 tables, views,<br/>triggers, indexes)]
    end
    UI -- "fetch, cookie (credentials: include)" --> API
    UI --> SSR
    SSR -- "API_INTERNAL_URL" --> API
    API --> SVC --> REPO --> T
    SVC --> AI
    AI -- "vectors" --> T
    AI -. "optional" .-> OL[Ollama local LLM]
```

## 2. Layers in the backend

| Layer | Folder | Responsibility | Example |
|---|---|---|---|
| Routers | `app/api/` | HTTP only: parse input, call one service, map errors to status codes | `admin.py` maps `StaleVersionError` to 409 |
| Schemas | `app/schemas/` | Pydantic input/output models; validation that mirrors the database CHECK constraints | `OpportunityIn` |
| Services | `app/services/` | Business rules and **transaction boundaries** (commit or roll back) | `admin_opportunity_service.update` |
| Repositories | `app/repositories/` | SQL, with every value as a bound parameter | `update_versioned` (`… WHERE version = :v`) |
| AI | `app/ai/`, `app/rag/` | Embeddings, PDF extraction, chunking, retrieval, answers | `rag/retrieve.py` (hybrid search with RRF) |
| Models and migrations | `app/models/`, `alembic/` | SQLAlchemy models; versioned schema changes | `0001_initial_schema` |
| Demos | `app/demos/` | Live database demonstrations with PASS/FAIL checks | `python -m app.demos all` |

**Why repositories use SQL text, not only the ORM:** the project focuses on database features. Window functions, `FILTER`,
`ON CONFLICT`, `FOR UPDATE`, recursive CTEs and pgvector operators are written directly, so they are visible,
explainable and testable. The ORM is used for models, migrations and simple inserts.

## 3. Request flow examples

### 3.1 Login
```mermaid
sequenceDiagram
    participant B as Browser
    participant A as FastAPI
    participant D as PostgreSQL
    B->>A: POST /api/auth/login {email, password}
    A->>A: throttle check (5 failures / 15 min)
    A->>D: SELECT user by lower(email)
    A->>A: Argon2id verify (dummy hash if the email is unknown)
    A-->>B: 200 + Set-Cookie oos_access (HttpOnly, SameSite=Lax)
    B->>A: later requests send the cookie automatically
    A->>D: load the user, check is_active and role (every request)
```

### 3.2 Admin edit with optimistic locking
```mermaid
sequenceDiagram
    participant A1 as Admin A
    participant A2 as Admin B
    participant API as FastAPI
    participant D as PostgreSQL
    A1->>API: GET listing (version 3)
    A2->>API: GET listing (version 3)
    A1->>API: PUT … version 3
    API->>D: UPDATE … WHERE id = :id AND version = 3 → 1 row, version 4
    API-->>A1: 200
    A2->>API: PUT … version 3
    API->>D: UPDATE … WHERE id = :id AND version = 3 → 0 rows
    API-->>A2: 409 {current_version: 4, updated_by: "Admin A"}
```

### 3.3 Document question (RAG)
```mermaid
flowchart LR
    Q[Question] --> E[Embed the question]
    E --> V[pgvector cosine search<br/>approved + ready chunks]
    Q --> K[Full-text search<br/>websearch_to_tsquery]
    V --> R[Reciprocal Rank Fusion k=60]
    K --> R
    R --> G{Grounding gate<br/>best sentence ≥ 0.40?}
    G -- no --> N["'Not found in the documents'"]
    G -- yes --> X[Extractive answer with page citations]
    X -. optional .-> L[Ollama rephrases<br/>only if it cites valid sources]
```

## 4. Frontend structure

| Route | Who | Purpose |
|---|---|---|
| `/` | everyone | Landing page with live statistics |
| `/opportunities`, `/opportunities/[slug]` | everyone (save, track and ask need login) | Discovery, detail, eligibility, assistant, similar listings |
| `/login`, `/register` | visitors | Authentication |
| `/dashboard` | logged in | Overview, top picks, application statistics |
| `/profile` | student | Profile and preferences |
| `/recommendations` | student | Recommendations with reasons |
| `/saved`, `/applications`, `/applications/[id]` | student | Saved list, application tracker |
| `/notifications` | logged in | Reminders and reminder settings |
| `/admin`, `/admin/opportunities`, `/admin/opportunities/new`, `/admin/opportunities/[id]`, `/admin/documents`, `/admin/analytics` | admin | Administration |
| `/status` | everyone | Live system check (API, PostgreSQL and pgvector versions) |

- **Server components** fetch data on the Next.js server and forward the user's cookie.
- **Client components** handle forms and buttons.
- The browser never stores the token in JavaScript.
- `proxy.ts` only redirects when there is no cookie at all. The API makes the real decision on every request.

## 5. Deployment views

| Mode | Database | API | Website |
|---|---|---|---|
| Development | Docker (`docker compose up -d`) | `uvicorn --reload` on the PC | `npm run dev` on the PC |
| Full Docker | container `db` | container `backend` (migrations and seed on start) | container `frontend` (standalone build) |
| CI | GitHub service container | the test runner | `npm run build` |

Details: docs/13 (Docker) and docs/14 (CI).

## 6. Key architecture decisions

| Decision | Alternative | Why this one |
|---|---|---|
| PostgreSQL + pgvector for both relational data and vectors | A separate vector database | One system, one transaction, joins between vectors and rules; zero cost |
| Local embeddings (fastembed, 384 dimensions) | OpenAI or other paid APIs | Free, offline, private; good enough for short texts |
| Extractive RAG by default | Always use an LLM | Cannot hallucinate; every sentence is quoted with its page. An LLM is optional |
| JWT in an httpOnly cookie | A token in localStorage | Not readable by injected scripts |
| Optimistic locking (version column) for editing forms | Locks held while a form is open | People keep forms open for minutes; holding a row lock that long blocks everyone else |
| `ON CONFLICT DO NOTHING` + UNIQUE for reminders | Check in Python first | A check followed by an insert has a race; the unique index does not |
| SQL in repositories | ORM only | advanced database features stay visible and testable |
