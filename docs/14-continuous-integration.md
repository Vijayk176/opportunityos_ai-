# 14. Continuous integration (GitHub Actions)

Phase 13. Every push to any branch, and every pull request, is checked automatically on GitHub's servers.
The workflow is in [`.github/workflows/ci.yml`](../.github/workflows/ci.yml). Results are on the repository's
**Actions** tab, and a ✔ or ✘ appears next to each commit.

## 1. The three jobs

```
backend  ─┐
          ├─► docker   (only runs when both test jobs pass)
frontend ─┘
```

| Job | Steps | What it proves |
|---|---|---|
| **Backend** | Start a fresh `pgvector/pgvector:0.8.7-pg17` service container → `pip install -r requirements-dev.txt` → generate a random `JWT_SECRET_KEY` for this run → `alembic upgrade head` → `alembic downgrade base` + `upgrade head` again → `python -m app.seed` → `pytest --cov` → `pip-audit` | The schema can be built from nothing, migrations can be undone and redone, every test passes on PostgreSQL 17, and no dependency has a known vulnerability |
| **Frontend** | `npm ci` → `npm run lint` → `npm test` → `npm run build` → `npm audit --omit=dev --audit-level=high` | The locked dependencies install, the code is lint-clean, the open-redirect tests pass, TypeScript compiles, and the production build works |
| **Docker** | `cp .env.example .env` → `docker compose --profile full build` | Both Dockerfiles still build |

## 2. Design decisions

- **A real database, not a mock.** The advanced database features (constraints, triggers, `ON CONFLICT`, pgvector,
  isolation levels) can only be tested against real PostgreSQL. The service container is created for the run
  and destroyed afterwards.
- **Same port as development (5433).** The tests use the same settings in CI as on your PC; only the values
  differ.
- **No real secrets.**
  - The database password is a throw-away value for a container that lives for a few minutes.
  - The JWT signing key is generated randomly in each run and never stored.
  - No GitHub Secrets are needed at all.
- **No 90 MB model download.** `EMBEDDING_PROVIDER=hashing`. The tests already use the hashing provider. The
  one test that needs the real model is **skipped** (reported as "1 skipped") when the model is not
  downloaded, instead of pretending to pass.
- **`permissions: contents: read`.** The workflow can read the code but cannot push, comment or publish.
- **`concurrency` with `cancel-in-progress`.** A new push to the same branch cancels the old run, which saves
  minutes.
- **Pinned versions.** The Python, Node, PostgreSQL and pgvector versions match the Docker setup and the
  versions used during development.
- **Coverage report.** `coverage.xml` is uploaded as a build artifact you can download from the run page.

## 3. Problems CI found before the first run

Rehearsing the backend job locally on a **brand-new database** showed two tests that only passed on a
database that had already been used:

| Test | Why it failed on a fresh database | Fix |
|---|---|---|
| `test_demos[advanced_sql]` check 5.7 | The audit log is empty until someone uses the app | Check 5.7 accepts an empty result and prints a note |
| `test_real_model_ranks_by_meaning` | With `EMBEDDING_PROVIDER=hashing` it tested the hashing provider by mistake | The test now always loads the real model, and is skipped if the model is not downloaded |

This is exactly the kind of "works on my machine" problem CI exists to catch.

## 4. Cost

GitHub Actions is free for public repositories. Private repositories get a monthly quota of free minutes on
the Free plan, which is far more than this project needs: one run takes a few minutes. Check the current
limits under *Settings → Billing* on GitHub, because quotas can change.

## 5. Results

- Sandbox rehearsal (fresh PostgreSQL 16 database, same steps): 161 passed, 1 failed (the expected
  PostgreSQL-17 version check, because the sandbox runs 16).
- GitHub Actions, first run (17 Dec 2026, commit 7c1c099, about 3.5 minutes in total): **all 3 jobs passed**.
  - Backend: 161 passed, 1 skipped (the real-model test, because the model is not downloaded in CI); coverage 91 %; pip-audit found no known vulnerabilities.
  - Frontend: lint clean; 3 tests passed; production build generated 22 routes; npm audit found 0 vulnerabilities.
  - Docker: both images built.
