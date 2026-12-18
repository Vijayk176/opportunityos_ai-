# OpportunityOS AI

[![CI](https://github.com/Vijayk176/opportunityos-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/Vijayk176/opportunityos-ai/actions/workflows/ci.yml)

An AI-assisted platform for discovering opportunities (scholarships, internships, fellowships, exchanges,
competitions) and managing applications, built on PostgreSQL and pgvector.

**Stack:**
- Next.js 16 · TypeScript · Tailwind CSS · shadcn/ui
- FastAPI · SQLAlchemy 2 · Alembic
- PostgreSQL 17 + pgvector
- Local embeddings (fastembed) · RAG
- Docker · GitHub Actions

Everything is free and runs locally.

> All listings and PDFs in this repository are **fictional sample data** (`is_sample_data = true`, `example.org`
> links). They are not real offers.

## What it does

| Feature | Highlights |
|---|---|
| Discovery | Ranked full-text search, filters, deadlines shown in the provider's time zone |
| Explainable eligibility | Every rule is shown as satisfied, failed or unknown. Similarity is never used to decide eligibility |
| Recommendations | Hybrid score (meaning + keywords + preferences), with reasons |
| Document assistant (RAG) | Answers quoted from official PDFs with page numbers; says "not found" instead of guessing |
| Application tracker | Stages, checklist, history; editing in two tabs never overwrites silently (409) |
| Admin and verification | Listing life cycle, official sources, verification rules, Admin A/B conflict detection |
| Notifications | Deadline reminders that are never duplicated (UNIQUE + `ON CONFLICT`) |
| Analytics | Charts computed from real rows only |

## Database concepts you can run live

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m app.demos all
```

The demos cover:
- transactions and savepoints;
- optimistic and pessimistic concurrency control (the lost update);
- isolation levels (non-repeatable read, write skew);
- `EXPLAIN ANALYZE` before and after indexes;
- window functions, recursive CTEs, LATERAL, ROLLUP, JSONB and a materialized view;
- duplicate-free notifications under concurrency.

See [docs/07](docs/07-database-demonstrations.md).

## Quick start (Docker)

1. Copy `.env.example` to `.env`, and set your own `POSTGRES_PASSWORD` and `JWT_SECRET_KEY`.
2. Run `docker compose --profile full up -d --build`.
3. Open http://localhost:3000. In development, the API docs are at http://localhost:8000/docs.

For the full step-by-step guide, including development without Docker, see
[docs/04-setup-guide.md](docs/04-setup-guide.md).

## Tests

| Where | Command | Result |
|---|---|---|
| Backend | `pytest -q --cov=app` | 162 passed, 91 % coverage |
| Frontend | `npm run lint` · `npm test` · `npm run build` | clean · 3 passed · 22 routes |
| CI | every push | backend, frontend and Docker jobs |

## Documentation

| # | Document |
|---|---|
| 01 | [Project overview](docs/01-project-overview.md) |
| 02 | [Requirements](docs/02-requirements.md) |
| 03 | [Architecture](docs/03-architecture.md) |
| 04 | [Setup guide](docs/04-setup-guide.md) |
| 05 | [Database design, data dictionary, normalisation](docs/05-database-design.md) |
| 06 | [API reference](docs/06-api-reference.md) |
| 07 | [Database demonstrations](docs/07-database-demonstrations.md) |
| 08 | [AI recommendations](docs/08-ai-recommendations.md) |
| 09 | [RAG document assistant](docs/09-rag-assistant.md) |
| 10 | [Admin and verification](docs/10-admin-and-verification.md) |
| 11 | [Notifications and analytics](docs/11-notifications-and-analytics.md) |
| 12 | [Security and testing](docs/12-security-and-testing.md) |
| 13 | [Docker](docs/13-docker.md) |
| 14 | [Continuous integration](docs/14-continuous-integration.md) |

## Demo accounts (local only)

These are synthetic accounts created by `python -m app.seed`. They are listed in
[backend/README.md](backend/README.md). Change or remove them before any real use.
