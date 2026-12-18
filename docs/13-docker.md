# 13. Running everything with Docker

Phase 12. One command starts the database, the API and the website. Development can still run the API and the
website directly on your PC, with only the database in Docker.

## 1. Two ways to run

| Mode | Command | Use it for |
|---|---|---|
| **Development** (as before) | `docker compose up -d`, then `uvicorn …` and `npm run dev` yourself | Writing code: instant reload, tests |
| **Full stack** | `docker compose --profile full up -d --build` | Demo or a fresh PC: nothing to install except Docker |

The API and website services have `profiles: ["full"]`. A plain `docker compose up -d` therefore still starts
only the database, so your development workflow does not change.

Do not run both modes at once. Both use ports 8000 and 3000. Stop `uvicorn` and `npm run dev` before
starting the full stack.

## 2. What happens on `docker compose --profile full up -d --build`

```
db (pgvector/pgvector:0.8.7-pg17)            healthy when pg_isready succeeds
  └─► backend (python:3.13-slim + FastAPI)   waits for db healthy
        entrypoint: alembic upgrade head  ->  python -m app.seed  ->  uvicorn
        healthy when GET /api/health returns 200 (API up AND database reachable)
          └─► frontend (node:24-alpine, Next.js standalone server)   waits for backend healthy
```

- **Migrations and seed run on every start.** Both are idempotent: Alembic applies only missing
  migrations, and the seed inserts only missing rows (it never overwrites or deletes). A second start prints
  "Seed complete: nothing new to insert (already seeded)."
- **Same data as development.** The database uses the named volume `opportunityos_pgdata`, the same one as
  before, so your listings, users and applications appear in both modes.
- **Shared folders.** `./uploads/documents` (uploaded PDFs) and `./models_cache` (the 90 MB embedding model)
  are mounted into the API container, so the model is not downloaded again.

## 3. Networking: localhost and service names

| Who calls the API | From where | Address |
|---|---|---|
| Your browser | your PC | `http://localhost:8000` (published port), built into the JavaScript as `NEXT_PUBLIC_API_URL` |
| Next.js server-side rendering | inside the frontend container | `http://backend:8000` (`API_INTERNAL_URL`; Docker's DNS resolves the service name) |
| The API | inside the backend container | `db:5432` (service name and the container port, not `localhost:5433`) |

`docker-compose.yml` overrides `POSTGRES_HOST=db` and `POSTGRES_PORT=5432` for the API. Everything else,
including all secrets, comes from the root `.env` file. No secret is written in `docker-compose.yml` or in a
Dockerfile.

## 4. Image design

| Choice | Why |
|---|---|
| Pinned base images (`python:3.13-slim`, `node:24-alpine`, `pgvector:0.8.7-pg17`) | Everyone builds the same thing |
| Dependencies copied and installed **before** the source code | Docker caches that layer, so a code change rebuilds in seconds |
| Frontend **multi-stage** build with `output: "standalone"` | The final image has only the compiled server, no source code and no dev dependencies |
| Non-root users (`appuser` uid 10001, `node`) | A bug in the app does not give root inside the container |
| `HEALTHCHECK` in both images plus `depends_on: condition: service_healthy` | Services start in the right order, and `docker compose ps` shows real health |
| `.dockerignore` | `.env`, `.venv`, `node_modules`, tests and caches never enter an image |
| `*.sh text eol=lf` in `.gitattributes` | The entrypoint script keeps Linux line endings even on Windows (a CRLF script fails with `/bin/sh^M`) |

Sizes measured in the sandbox: backend 819 MB (mostly onnxruntime and PyMuPDF for the AI features), frontend
327 MB.

## 5. Everyday commands (run from the project root)

| Task | Command |
|---|---|
| Start everything (build if needed) | `docker compose --profile full up -d --build` |
| See status and health | `docker compose --profile full ps` |
| Follow the API log | `docker compose logs -f backend` |
| Run a command inside the API container | `docker compose exec backend python -m app.rag samples` |
| Run the database demos inside Docker | `docker compose exec backend python -m app.demos all` |
| Stop everything (data is kept) | `docker compose --profile full down` |
| Back to development mode (database only) | `docker compose up -d` |

`docker compose down -v` would also **delete the database volume** and all your data. It is not needed for
anything in this project.

## 6. Verified in the sandbox (Linux, Docker 29.9.3)

- All three containers reached **healthy**.
- `/status` showed PostgreSQL 17.12 and pgvector 0.8.7.
- Student: logged in, saved a listing, and the deadline reminder appeared on `/notifications`.
- Admin: `/admin/analytics` loaded.
- `docker compose exec backend python -m app.rag samples` added the 3 sample PDFs. The files were written to
  the shared `uploads/documents` folder, and the embedding model loaded from the shared `models_cache`.
- After `docker compose restart backend`, the seed printed "nothing new to insert".
- `pytest -q` against the Docker database (PostgreSQL 17): **162 passed**.

Sandbox note: the sandbox's network proxy needed its certificate added to a temporary copy of the
Dockerfiles. That copy is not in the repository, and a normal PC needs nothing extra.

Windows test PC (Windows, Docker Desktop), 17 Dec 2026:
- First build: about 382 s for both images.
- First start: the frontend failed with `ports are not available ... 3000` because an old `npm` server (node.exe) was still running.
- After stopping that process, all three containers showed **(healthy)**.

## 7. Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `port is already allocated` / `ports are not available` (8000 or 3000) | `uvicorn` or `npm run dev` is still running. Stop it with Ctrl+C. If you cannot find that window, run `netstat -ano \| findstr :3000` and note the PID on the `LISTENING` line. Check it with `tasklist /FI "PID eq <pid>"`, and if it is `node.exe`, stop it with `taskkill /PID <pid> /F`. Then run `docker compose --profile full up -d` again |
| Backend keeps restarting; the log shows `password authentication failed` | `.env` values changed after the volume was created. The database keeps its first password. Put the original password back in `.env` |
| Website says "The OpportunityOS API is not reachable." | Check `docker compose --profile full ps`. The backend must be `healthy` |
| First `--build` takes several minutes | It downloads the base images and Python/npm packages once. Later builds use the cache |
| Linux only: upload fails with permission denied | The API runs as uid 10001. Run `sudo chown -R 10001 uploads models_cache`. Docker Desktop on Windows does not need this |
