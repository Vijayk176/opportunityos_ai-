# OpportunityOS AI — Backend (FastAPI)

All commands run from this `backend/` folder with the virtual environment active.
The database must be running first: `docker compose up -d` (from the project root).

| Task | Command (Windows PowerShell) |
|---|---|
| Create venv (once) | `py -3.13 -m venv .venv` |
| Activate venv | `.\.venv\Scripts\Activate.ps1` |
| Install dependencies | `python -m pip install -r requirements-dev.txt` |
| Apply migrations | `alembic upgrade head` |
| Show current migration | `alembic current` |
| Load seed data (safe to repeat) | `python -m app.seed` |
| Run the API | `uvicorn app.main:app --reload --port 8000` |
| API docs | http://localhost:8000/docs |
| Download the AI model + embed listings (once, ~90 MB) | `python -m app.ai embed` |
| Create due deadline reminders for everyone (safe to repeat) | `python -m app.notify` |
| Run tests | `pytest -v` |
| Tests + coverage report | `pytest -q --cov=app --cov-report=term` |
| Scan dependencies for known vulnerabilities | `pip-audit -r requirements-dev.txt` |

## Seed data

`python -m app.seed` inserts reference data (countries, degree levels, fields, categories),
12 **fictional sample opportunities** and two demo accounts. It is idempotent: running it
again inserts nothing new. Every sample opportunity has `is_sample_data = true`,
`verification_status = 'unverified'` and `example.org` links — none of it is a real offer.

## Demo accounts (local development only)

| Role | Email | Password |
|---|---|---|
| Administrator | `admin@example.com` | `AdminDemo#2026` |
| Student | `student@example.com` | `StudentDemo#2026` |

These are synthetic credentials for a local demo. Change them with the `DEMO_*` variables in
`.env` **before** the first seed. Passwords are stored only as Argon2 hashes.

## database demonstrations

```powershell
python -m app.demos          # list
python -m app.demos all      # transactions, concurrency, isolation, indexes, advanced SQL
```
Backup / restore test (run from the project root): `scripts\backup.ps1`, `scripts\restore-test.ps1`.
Full explanation: [docs/07-database-demonstrations.md](../docs/07-database-demonstrations.md).

## AI recommendations

```powershell
python -m app.ai embed            # embed listings that have no vector yet (first run downloads the model)
python -m app.ai embed --rebuild  # embed every listing again
```
Full explanation: [docs/08-ai-recommendations.md](../docs/08-ai-recommendations.md).

## Document assistant (RAG)

```powershell
alembic upgrade head                 # adds document_chunks.embedding_model (migration 0002)
python -m app.rag samples            # create + index 3 fictional sample PDFs (safe to repeat)
python -m app.rag ask "What IELTS score do I need?" --slug sample-masters-scholarship-ai-germany
python -m app.rag reembed            # after changing the embedding model
```
Uploaded PDFs are stored in `uploads/documents/` (ignored by Git). Full explanation:
[docs/09-rag-assistant.md](../docs/09-rag-assistant.md).
