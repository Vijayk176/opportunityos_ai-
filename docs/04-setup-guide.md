# 04. Setup guide (Windows, from zero)

This guide brings a fresh Windows PC to a running OpportunityOS AI. There are two routes:
- **A. Docker only:** the quickest way, for a demo.
- **B. Development:** for changing the code.

Commands are for **PowerShell**. Run each command on its own line.

## 0. Requirements

| Tool | Version used | Check with | Needed for |
|---|---|---|---|
| Git | any recent | `git --version` | both routes |
| Docker Desktop (WSL 2 backend) | 29.x | `docker --version` | both routes |
| Python | 3.13 | `py -3.13 --version` | route B |
| Node.js | 24 LTS (npm 11) | `node --version` | route B |
| VS Code | any | — | recommended |

Hardware used during development: Intel i5-8365U with 16 GB RAM. Docker needs about 6 GB of free disk space
for its images, and the AI model needs about 90 MB.

## 1. Get the code and the settings file

```powershell
cd D:\Projects
```
```powershell
git clone https://github.com/Vijayk176/opportunityos-ai.git
```
```powershell
cd opportunityos-ai
```
```powershell
Copy-Item .env.example .env
```
Open `.env` in VS Code and set:
- `POSTGRES_PASSWORD`: any long password of your own.
- `JWT_SECRET_KEY`: a random value. Generate one with
  `python -c "import secrets; print(secrets.token_urlsafe(48))"`.

`.env` is in `.gitignore`. Never commit it.

## A. Docker only

```powershell
docker compose --profile full up -d --build
```
```powershell
docker compose --profile full ps
```
Wait until all three containers show `(healthy)`. The first build takes several minutes.

Open http://localhost:3000. The demo accounts are listed in `backend/README.md`. They are local, synthetic
accounts.

Optional extras:
- Add the sample PDFs for the document assistant: `docker compose exec backend python -m app.rag samples`
- Run all database demos: `docker compose exec backend python -m app.demos all`

Stop everything with `docker compose --profile full down`. Your data is kept in the volume.

## B. Development

**Database only, in Docker:**
```powershell
docker compose up -d
```

**Backend** (new terminal):
```powershell
cd backend
```
```powershell
py -3.13 -m venv .venv
```
```powershell
.\.venv\Scripts\Activate.ps1
```
```powershell
python -m pip install -r requirements-dev.txt
```
```powershell
alembic upgrade head
```
```powershell
python -m app.seed
```
```powershell
python -m app.ai embed
```
(This downloads the AI model, about 90 MB, once.)
```powershell
python -m app.rag samples
```
```powershell
uvicorn app.main:app --reload --port 8000
```
Check: http://localhost:8000/api/health should show `"status":"ok"`.

**Frontend** (another new terminal):
```powershell
cd frontend
```
```powershell
Copy-Item .env.example .env.local
```
```powershell
npm ci
```
```powershell
npm run dev
```
Open http://localhost:3000.

**Tests:**
- Backend: run `pytest -q` in `backend`. Expected: 162 passed.
- Frontend: run `npm test` and `npm run lint` in `frontend`.

## Troubleshooting

| Problem | Fix |
|---|---|
| `Activate.ps1 cannot be loaded because running scripts is disabled` | Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, then try again |
| Website says "The OpportunityOS API is not reachable." | The backend is not running. Start `uvicorn`, or check `docker compose --profile full ps` |
| Port 3000 or 8000 already in use | See the troubleshooting table in docs/13 (`netstat`, `tasklist`, `taskkill`) |
| `password authentication failed` | `.env` changed after the database volume was created. Use the original password |
| `npm ci` changed `package-lock.json` | It should not. Run `git restore frontend/package-lock.json`, and use `npm ci`, not `npm install` |
| Docker Desktop: disk full | Run `docker system prune` (it removes unused images and build cache, NOT volumes), then check free space |
| Model download fails | Set `EMBEDDING_PROVIDER=hashing` in `.env`. Everything works, with keyword-level matching instead of meaning |
