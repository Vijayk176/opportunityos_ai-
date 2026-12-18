#!/bin/sh
# Runs every time the backend container starts. Both steps are safe to repeat:
#   alembic upgrade head  applies only migrations that are not applied yet
#   python -m app.seed    inserts only rows that do not exist yet (never overwrites, never deletes)
set -e
echo "[entrypoint] applying database migrations"
alembic upgrade head
echo "[entrypoint] loading seed data (idempotent)"
python -m app.seed
echo "[entrypoint] starting: $*"
exec "$@"
