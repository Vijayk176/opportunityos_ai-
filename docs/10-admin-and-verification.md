# 10 · Admin Dashboard, Verification and Optimistic Locking

## Pages (administrators only)
| Page | What it does |
|---|---|
| `/admin` | Live counts: students, published listings, applications, documents; listings by status and verification; deadlines in the next 14 days; warning when published listings need review |
| `/admin/opportunities` | All listings (any status) with search and status filter, documents, applications and version |
| `/admin/opportunities/new` | Create a listing. It is always saved as an **unverified draft** |
| `/admin/opportunities/{id}` | Edit all fields and eligibility rules; publish / send to review / archive; official sources; verification with history |
| `/admin/documents` | Upload official PDFs, approve / reject, delete permanently (with confirmation) |

Students who open these pages see "Administrator access required". The real protection is the API, which returns
**403** to non-admins (`require_admin` dependency).

## Optimistic concurrency control (the Admin A / Admin B demo, in the real app)
Every listing has a `version` column. The edit form remembers the version it loaded and sends it back:

```sql
UPDATE opportunities SET ..., version = version + 1
WHERE id = :id AND version = :version_the_admin_loaded
RETURNING version;
```

* 1 row updated → saved, the version goes up by one.
* 0 rows updated → somebody saved first → the transaction is rolled back and the API returns **409 Conflict**
  with the current version and who saved it. Nothing is overwritten (no "lost update").

The page shows a yellow banner: *"Someone else saved this listing after you opened it. Your changes were NOT
saved."* The admin's typed edits stay in the form so they can be copied. **Load the latest version** reloads.

**Why optimistic and not `SELECT ... FOR UPDATE`?** An admin may keep a form open for 20 minutes. A row lock held
that long would block every other writer. Conflicts between admins are rare, so checking at save time is cheaper
and never blocks anyone. The same check protects publishing and verification. Every action sends the version.

**How to see it yourself:** open the same listing in two browser tabs. Save in tab 1, then save in tab 2.
Tab 2 shows the conflict banner. Test: `tests/test_admin_opportunities.py::test_admin_a_and_admin_b_conflict`.

## Transactions
Each save is one transaction:
1. The versioned `UPDATE` of the listing.
2. Degree levels, fields and eligibility rules are replaced. Deleting a rule cascades to `eligibility_rule_countries`.
3. A `verification_events` row is added when a verified listing is demoted.
4. An `audit_logs` row records which fields changed and the version.
5. `COMMIT`.

If any step fails, everything rolls back. Re-embedding the text for recommendations happens **after** the commit,
because it is slow. If it fails, the edit is still saved and the vector is rebuilt on the next recommendation request.

## Verification workflow (honest labels)
* New listings are `unverified`. Nothing becomes "verified" automatically, and AI extraction never verifies anything.
* **Verified** needs a person, a note, and a chosen official source. The source's `last_checked_at` is updated.
* **Sample listings can never be verified.** They are fictional (422).
* Editing a **key fact** of a verified listing sets it back to `needs_review`, with a history entry naming the fields.
  Key facts are: deadline, rolling flag, funding, application link, country, organization, degree levels, fields
  and rules. A wording change (title, summary, description) keeps "verified".
* The history card lists every verification event: who, when, which source, and the note.

## Life cycle
`draft → under_review → published → archived` (an archived listing can go back to draft). A published listing is never
deleted: `applications.opportunity_id` is `ON DELETE RESTRICT`, so students' tracking history is protected. Publishing
sets `published_at` (a CHECK constraint requires it) and is refused if the deadline has already passed.

## Other database rules used here
* **One primary source per listing:** a partial UNIQUE index `(opportunity_id) WHERE is_primary`. Making a new
  primary source demotes the old one first, in the same transaction.
* **Same URL twice on one listing:** `UNIQUE (opportunity_id, url)` → readable 422.
* **Slugs:** generated from the title (`-2`, `-3` if taken). `UNIQUE (slug)` is the final guard if two admins create
  the same title at the same moment.
* **Deleting a document:** the row and its chunks (`ON DELETE CASCADE`) go in one transaction. The file is removed
  only **after** the commit succeeded.
* **Deadlines** are stored as `timestamptz` plus the provider's time zone name. The form shows 23:59 *Berlin time* to
  an admin in Karachi.

## Evidence
* `tests/test_admin_opportunities.py`: 18 tests. They cover RBAC (401/403), draft and unverified defaults, unique slug,
  7 validation messages, edit with re-embedding, the Admin A/B conflict, the life cycle, publishing after the
  deadline, the verification workflow and demotion, sample-data protection, the primary source, document
  review and delete, and overview counts.
* Claude's sandbox browser check (2026-12-17):
  * create a listing with a rule; the deadline round-tripped as 23:59 Europe/Berlin
  * publish, add a source, verify
  * **two-tab conflict**: tab B got the banner, its edit was kept in the form, and the reload showed tab A's text
    (version 4)
  * editing the deadline set the listing to "Needs review" (version 5)
  * PDF upload (1 page, 1 chunk); a duplicate was refused; reject, then delete permanently
  * a student got "Administrator access required"
* Screenshots: `phase10-admin-overview.png`, `phase10-admin-edit.png`, `phase10-conflict.png`,
  `phase10-admin-documents.png`.
