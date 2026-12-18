# 12. Security review and testing

Phase 11. This chapter covers what was checked, what was found and fixed, the tests that now guard each
point, and the honest limits that remain.

## 1. How the review was done

1. **Read the code**, area by area, against the OWASP Top 10: authentication, sessions, access control,
   injection, uploads, configuration, secrets.
2. **Searched the code automatically**:
   - every f-string inside SQL (`text(f"...")`) was checked for user input,
   - the whole Git history was searched for keys and passwords.
3. **Scanned the dependencies** for known vulnerabilities (CVE databases).
4. **Fixed** each finding and wrote a **test that fails without the fix**.

## 2. Findings

| # | Area | Finding | Severity | Status |
|---|---|---|---|---|
| 1 | Login redirect | `/login?next=/\evil.example` sent the user to another site after login: browsers read `\` as `/`, so `/\evil.example` means `//evil.example` (an "open redirect", useful for phishing) | Medium | **Fixed**: `frontend/src/lib/safe-next.ts` also rejects backslashes and control characters. Tests: `npm test` |
| 2 | Brute force | Unlimited password guesses | Medium | **Fixed**: after 5 failures for one email + IP within 15 minutes, login answers 429 with a `Retry-After` header, even for the correct password |
| 3 | Configuration | A weak or example `JWT_SECRET_KEY` was accepted | Medium | **Fixed**: production refuses to start (placeholder or < 32 characters, or `AUTH_COOKIE_SECURE=false`); development prints a warning |
| 4 | Headers | No browser security headers | Low | **Fixed**: the API and Next.js send `nosniff`, `X-Frame-Options: DENY` and a Referrer-Policy; API GET responses send `Cache-Control: no-store` |
| 5 | Information | `/docs` and `/openapi.json` were public in every environment | Low | **Fixed**: hidden when `APP_ENV=production` |
| 6 | CORS | Allowed all methods and headers | Low | **Tightened**: only the methods and headers the frontend uses; origins are an explicit list |
| 7 | Framework | Next.js sent `X-Powered-By` | Info | **Fixed**: `poweredByHeader: false` |

## 3. Checked and already safe (no change needed)

| Area | Evidence |
|---|---|
| Password storage | Argon2id (`pwdlib`). A dummy hash is checked when the email does not exist, so response time does not reveal which emails are registered |
| Login errors | The same message and status for an unknown email and a wrong password |
| Session cookie | `HttpOnly` (JavaScript cannot read it), `SameSite=Lax` (CSRF protection), `Secure` setting for HTTPS |
| Tokens | The algorithm is fixed server-side (no `alg=none` or algorithm switching); `exp`, `iat` and `sub` are required |
| Roles | The role is read from the **database** on every request, never trusted from the token. A deactivated user is locked out immediately |
| Registration | Cannot set `role` or `is_active` (no mass assignment). Admin accounts cannot self-register |
| IDOR | Another user's application or notification answers **404**, the same as a missing one, so ids cannot be probed |
| SQL injection | All values are bound parameters (`:name`). The f-strings in SQL insert only fixed column lists or code-chosen fragments. `sort` is a Literal type, so an unknown value is a 422 |
| LIKE wildcards | `%` and `_` in a search are escaped (`_escape_like`) |
| Uploads | Admin-only. At most 10 MB is read into memory. The file must parse as a PDF. It is stored under a random name, not the uploaded name, and a SHA-256 UNIQUE constraint refuses duplicates |
| Documents | Only approved and ready documents are served to students |
| Secrets in Git | `.env` is in `.gitignore`. A history search found only the placeholders in `.env.example` and the synthetic demo passwords (local-only, documented) |
| Dependencies | `pip-audit -r requirements-dev.txt`: **No known vulnerabilities found**. `npm audit`: **found 0 vulnerabilities** (sandbox, 17 Dec 2026; rerun before submitting, because new CVEs appear all the time) |

## 4. Security tests (`backend/tests/test_security.py`, 22 tests)

| Test | Attack it guards against |
|---|---|
| passwords_are_stored_as_argon2id_hashes | Leaked database reveals passwords |
| mass_assignment_cannot_create_an_admin | `"role": "admin"` in the registration body |
| login_error_does_not_reveal_whether_an_email_exists | User enumeration |
| session_cookie_is_httponly_and_samesite | Token theft by XSS, CSRF |
| login_is_throttled / resets / window_expires | Password guessing |
| forged_expired_and_unsigned_tokens_are_rejected | Forged JWT, `alg=none`, expired or garbage token |
| role_comes_from_the_database_not_the_token | Signed token that claims `admin` |
| deactivated_user_is_locked_out_immediately | Disabled account keeps using an old token |
| every_admin_endpoint_rejects_anonymous_and_students | Broken access control. The list of admin endpoints is read from the OpenAPI schema, so a **new** admin endpoint is tested automatically |
| search_is_safe_against_sql_injection (5 payloads) | `'; DROP TABLE users; --`, `' OR '1'='1`, … |
| unknown_sort_value_is_rejected | Injection through ORDER BY |
| security_headers / cors_only_allows_the_configured_frontend | Clickjacking, MIME sniffing, cross-site reads |
| production_refuses_placeholder_secrets / development_only_warns / api_docs_are_hidden_in_production | Unsafe deployment |

Frontend: `npm test` runs `src/lib/safe-next.test.mts` with Node's built-in test runner. It has 3 tests,
including 8 open-redirect attack strings.

## 5. Test suite and coverage

| Command | Sandbox result (PostgreSQL 16) |
|---|---|
| `pytest -q` | 161 passed, 1 failed (the PostgreSQL-17 version check, which only fails in the sandbox) |
| `pytest -q --cov=app --cov-report=term` | **91 %** line coverage (3747 statements, 333 not run) |
| `npm test` | 3 passed |
| `npm run lint` / `npm run build` | clean |

Windows test PC (Windows, PostgreSQL 17): **162 passed in 89.36s**; pip-audit: No known vulnerabilities found; npm test: 3 passed.

The code that tests do not run is mostly command-line entry points (`__main__.py` files, `app/notify.py`,
`app/rag/sample_docs.py`). They are run by hand during the demo instead.

Test files by area:
- auth
- discovery
- profile and eligibility
- applications (including optimistic locking)
- recommendations
- RAG
- admin (including the Admin A/B conflict)
- notifications
- security
- database demos (every demo must pass and leave no data behind)

Each API test runs inside a transaction that is rolled back, so the database is unchanged after the suite.

## 6. Known limits (honest)

- **Logout does not revoke a token.** JWTs are stateless: a copied token stays valid until it expires
  (8 hours). The cookie is `HttpOnly`, which makes copying it hard. A deny-list table or a `token_version`
  column would fix this, at the cost of one more lookup per request.
- **The login throttle lives in memory.** It resets when the API restarts and is counted separately in each
  API process. That is fine for this single-process local project; a shared store (a database table or Redis)
  would be needed for several servers.
- **No Content-Security-Policy.** Next.js inserts inline scripts. A strict CSP needs per-request nonces, which
  conflicts with the static prerendering this app uses. React escapes all text output, and no code uses
  `dangerouslySetInnerHTML`.
- **HTTPS** is a deployment concern. Locally the app runs on `http://localhost`; set `AUTH_COOKIE_SECURE=true`
  behind HTTPS.
- **Demo accounts** have published passwords on purpose (local demo only). Change or remove them before any
  real use.

## 7. Quick answers

- *Why Argon2id and not SHA-256?* SHA-256 is fast, so attackers can try billions of guesses per second.
  Argon2id is deliberately slow and memory-hard, and it adds a random salt.
- *Why `httpOnly` cookies instead of localStorage?* JavaScript (including injected scripts) cannot read an
  httpOnly cookie, while it can read localStorage.
- *Why 404 instead of 403 for someone else's application?* A 403 would confirm that the id exists.
- *How do you know every admin endpoint is protected?* A test reads every `/api/admin` path from the OpenAPI
  schema and calls it as an anonymous user (expects 401) and as a student (expects 403).
