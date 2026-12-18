# 06. API reference

The backend is a REST API built with FastAPI. While the API runs in development, the **interactive
documentation** is at http://localhost:8000/docs: every endpoint with its request and response schema and a
"Try it out" button. Production hides it (see docs/12).

This table was **generated from the running code** (`app.openapi()`), so it lists exactly the 53 operations
that exist.

## Conventions

| Topic | Rule |
|---|---|
| Base path | Every endpoint starts with `/api` |
| Authentication | The httpOnly cookie `oos_access`, set by `/api/auth/login` or `/api/auth/register`. API clients and Swagger can send `Authorization: Bearer <token>` instead |
| Roles | Endpoints under `/api/admin` need the `admin` role. Students get **403**; requests that are not logged in get **401** |
| Ownership | Another user's application or notification answers **404**, not 403, so ids cannot be probed |
| Validation errors | **422** with FastAPI's standard `detail` list |
| Concurrency conflicts | **409** when the `version` you send is out of date. For admin listings the body includes `current_version`, `updated_at` and `updated_by` |
| Duplicates | **409** (email already registered, application already tracked, same PDF uploaded twice) |
| Brute force | **429** with a `Retry-After` header after 5 failed logins (docs/12) |
| Pagination | `page` and `page_size` query parameters. The response includes `total`, which is computed in the same query with `count(*) OVER ()` |

## health

| Method | Path | Summary |
|---|---|---|
| GET | `/api/health` | Health |

## public

| Method | Path | Summary |
|---|---|---|
| GET | `/api/public/stats` | Headline numbers for the landing page, calculated from published listings. |

## auth

| Method | Path | Summary |
|---|---|---|
| POST | `/api/auth/register` | Create a STUDENT account and sign it in. Admin accounts cannot self-register. |
| POST | `/api/auth/login` | Login |
| POST | `/api/auth/logout` | Logout |
| GET | `/api/auth/me` | Me |

## admin

| Method | Path | Summary |
|---|---|---|
| GET | `/api/admin/overview` | Counts computed live from the database. |
| GET | `/api/admin/analytics` | Charts for the admin analytics page. Nothing here is hardcoded: every value is a SQL aggregate. |
| POST | `/api/admin/notifications/run` | Create every deadline reminder that is due for all students. Safe to press repeatedly. |
| GET | `/api/admin/reference` | Reference |
| GET | `/api/admin/opportunities` | List Opportunities |
| POST | `/api/admin/opportunities` | New listings always start as an unverified draft. |
| GET | `/api/admin/opportunities/{opportunity_id}` | Get Opportunity |
| PUT | `/api/admin/opportunities/{opportunity_id}` | Send the version you loaded. 409 if someone saved in between (optimistic concurrency control). |
| POST | `/api/admin/opportunities/{opportunity_id}/status` | Change Status |
| POST | `/api/admin/opportunities/{opportunity_id}/verification` | Only a person can verify a listing, against a named official source. Sample data can never be verified. |
| POST | `/api/admin/opportunities/{opportunity_id}/sources` | Add Source |
| DELETE | `/api/admin/opportunities/{opportunity_id}/sources/{source_id}` | Delete Source |
| GET | `/api/admin/documents` | List Documents |
| PATCH | `/api/admin/documents/{document_id}` | Rejected documents disappear from the assistant and from download at once. |
| DELETE | `/api/admin/documents/{document_id}` | Removes the document and its chunks (one transaction), then the file. This cannot be undone. |

## assistant

| Method | Path | Summary |
|---|---|---|
| POST | `/api/admin/documents` | Admin only. Extract, chunk, embed and store a PDF in one transaction. Admin uploads are approved. |
| GET | `/api/opportunities/{slug}/documents` | Approved official documents of a listing (public, like the listing itself). |
| GET | `/api/documents/{document_id}/file` | The PDF itself, shown inline. Add #page=N to the URL to open a cited page. |
| POST | `/api/opportunities/{slug}/ask` | Answer a question from this listing's approved documents, with page citations. |

## opportunities

| Method | Path | Summary |
|---|---|---|
| GET | `/api/opportunities` | Search Opportunities |
| GET | `/api/opportunities/filters` | Options + counts for the filter bar, computed from real published listings. |
| GET | `/api/opportunities/{slug}` | Opportunity Detail |
| GET | `/api/me/saved` | My Saved |
| PUT | `/api/me/saved/{opportunity_id}` | PUT is idempotent: saving the same item twice leaves exactly one saved row. |
| DELETE | `/api/me/saved/{opportunity_id}` | Unsave Opportunity |

## applications

| Method | Path | Summary |
|---|---|---|
| GET | `/api/applications` | List Applications |
| POST | `/api/applications` | Create Application |
| GET | `/api/applications/stats` | Dashboard numbers, calculated from the student's own rows. |
| GET | `/api/applications/{application_id}` | Get Application |
| PATCH | `/api/applications/{application_id}` | Update Application |
| DELETE | `/api/applications/{application_id}` | Delete Application |
| POST | `/api/applications/{application_id}/status` | Change Status |
| POST | `/api/applications/{application_id}/tasks` | Add Task |
| PATCH | `/api/applications/{application_id}/tasks/{task_id}` | Update Task |
| DELETE | `/api/applications/{application_id}/tasks/{task_id}` | Delete Task |

## profile

| Method | Path | Summary |
|---|---|---|
| GET | `/api/me/profile` | My Profile |
| PUT | `/api/me/profile` | Update My Profile |
| GET | `/api/reference/profile-options` | Choices for the profile form (degree levels, fields, countries, categories). |
| GET | `/api/opportunities/{slug}/eligibility` | Rule-by-rule check of the logged-in student's profile. Satisfied, failed and unknown are kept separate. |

## recommendations

| Method | Path | Summary |
|---|---|---|
| GET | `/api/me/recommendations` | Hybrid ranking: semantic + keyword + preferences, after the eligibility filter. Every item has reasons. |
| GET | `/api/opportunities/{slug}/similar` | Open listings closest in meaning to this one (pgvector cosine distance). Public, like the listing. |

## notifications

| Method | Path | Summary |
|---|---|---|
| GET | `/api/notifications` | Creates any reminders that are now due for this user, then returns the newest first. |
| GET | `/api/notifications/unread-count` | Unread Count |
| POST | `/api/notifications/read-all` | Read All |
| POST | `/api/notifications/{notification_id}/read` | Read One |
| GET | `/api/notifications/preferences` | Get Preferences |
| PUT | `/api/notifications/preferences` | Put Preferences |
