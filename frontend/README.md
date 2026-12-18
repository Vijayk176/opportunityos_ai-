# OpportunityOS AI — Frontend (Next.js)

Next.js 16 (App Router) · TypeScript · Tailwind CSS v4 · shadcn/ui-style components · Lucide icons.

All commands run from this `frontend/` folder. The backend API must be running on
http://localhost:8000 for live data (see `../backend/README.md`).

| Task | Command |
|---|---|
| Install dependencies (exactly as locked) | `npm ci` |
| Configure API URL (once) | `Copy-Item .env.example .env.local` |
| Development server | `npm run dev` → http://localhost:3000 |
| Lint | `npm run lint` |
| Unit tests (open-redirect guard) | `npm test` |
| Scan dependencies for known vulnerabilities | `npm audit` |
| Type check | `npx tsc --noEmit` |
| Production build | `npm run build` then `npm start` |

### Why `npm ci` and not `npm install`

`npm ci` installs exactly what `package-lock.json` says and **never edits that file**. `npm install`
may rewrite the lock file (different npm versions write it slightly differently), which then shows up
as `M frontend/package-lock.json` in `git status` and blocks `git switch`. Use `npm install <package>`
only when you deliberately add a new package, and commit the lock file with it.

## Structure

```
src/
  app/                 Routes (App Router): page.tsx = a page, layout.tsx = shared shell
    page.tsx           Landing page (live stats from the API)
    status/page.tsx    System status: API, PostgreSQL, pgvector
    not-found.tsx      Custom 404
    error.tsx          Error boundary with "Try again"
  components/
    ui/                Reusable primitives (Button, Card, Badge) in the shadcn/ui style
    layout/            Header, footer, logo
    landing/           Landing page sections
  lib/
    api.ts             Typed API client (all backend calls go through here)
    types.ts           TypeScript mirrors of backend response schemas
    utils.ts           cn() helper for Tailwind class names
```

To add more shadcn/ui components later: `npx shadcn@latest add <component>` (uses `components.json`).
