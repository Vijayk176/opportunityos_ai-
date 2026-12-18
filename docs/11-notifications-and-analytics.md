# 11. Notifications and analytics

Phase 10 Step 2. Deadline reminders that can never be duplicated, notices when an admin changes a listing a
student is watching, and an admin analytics page where every number is a SQL aggregate.

## 1. What a student gets

| Notification | When | `type` | Dedupe key |
|---|---|---|---|
| "Deadline coming up: …" | A saved or tracked listing closes within the student's reminder window (default 7 days) | `deadline_upcoming` | `deadline:{listing}:{deadline epoch}:window` |
| "Closes within 24 hours: …" | The same listing enters its final 24 hours | `deadline_upcoming` | `deadline:{listing}:{deadline epoch}:final` |
| "Your target date is near: …" | The student's own `personal_deadline` on an application is near | `reminder` | `personal:{application}:{date}` |
| "Deadline changed: …" | An admin moves the deadline of a published listing the student watches | `system` | `deadline-changed:{listing}:{new epoch}` |
| "No longer listed: …" | An admin unpublishes or archives a listing the student watches | `status_changed` | `unlisted:{listing}:{version}` |

"Watching" means saved, or tracked in an application that is still `interested`, `planning` or `in_progress`.
A listing that is both saved and tracked gives one reminder, because the query uses `UNION`, which removes
duplicate rows.

Students see a bell with the unread count in the header, and the `/notifications` page lists the
notifications, marks them read, and holds the reminder settings: 0 to 90 days, the same limits as the
`CHECK (reminder_days_before BETWEEN 0 AND 90)` constraint, plus an on/off switch.

## 2. Why there are never duplicates

The rule lives in the database, not in Python:

```sql
-- from migration 0001
UNIQUE (user_id, dedupe_key)            -- constraint uq_notifications_user_id_dedupe_key

-- every insert
INSERT INTO notifications (...) SELECT ... ON CONFLICT (user_id, dedupe_key) DO NOTHING RETURNING id;
```

Reminders are created whenever they might be needed:
- when the student loads a page (the bell asks for the unread count),
- when an admin presses **Send due reminders now** on `/admin/analytics`,
- when `python -m app.notify` runs (Windows Task Scheduler or cron can run it daily at no cost).

Several of these can run at the same moment. A check in Python ("does it exist? if not, insert") would have a
race: two transactions could both see "not there" and both insert. With a unique index, the second
transaction's insert **waits** until the first commits, then sees the conflict and skips the row.

Proof: `python -m app.demos notifications` (also part of `python -m app.demos all`).

| Check | What it shows |
|---|---|
| second_generator_waits_for_first | B is blocked while A's transaction is still open |
| first_generator_created_two | A creates 2 reminders (the 3-day window and the final 24 hours) |
| second_generator_created_none | after A commits, B inserts 0 rows |
| eight_parallel_reruns_create_nothing | 8 more generators in parallel create 0 |
| exactly_two_rows_stored | the table really holds 2 rows |
| plain_duplicate_insert_rejected | an INSERT without ON CONFLICT fails with UniqueViolation |

Sandbox run (PostgreSQL 16): 6 passed, 0 failed.

## 3. Atomic notices from admin edits

When an admin edits a published listing's deadline, the notice is inserted **inside the same transaction** as
the `UPDATE … WHERE version = :v`. If the save fails (for example a 409 conflict from optimistic locking), the
transaction rolls back and no student is told about a change that never happened. The test
`test_admin_deadline_change_notifies_watchers_in_the_same_transaction` checks this.

## 4. Indexes used

- `uq_notifications_user_id_dedupe_key` (unique, `user_id, dedupe_key`): duplicate protection and `ON CONFLICT`.
- `ix_notifications_user_unread` (partial: `WHERE NOT is_read`, on `user_id, created_at DESC`): the bell count
  and the unread list. Read notifications are not in this index at all, so it stays small as history grows.

## 5. Admin analytics (`/admin/analytics`)

`GET /api/admin/analytics` (admins only) returns the data, computed by `app/repositories/analytics_repository.py`:

| Chart | SQL technique |
|---|---|
| Activity per week, last 12 weeks (new students, applications started, applications submitted) | `generate_series` + `LEFT JOIN`, so empty weeks show as 0 |
| Applications by stage | `unnest(ARRAY[...]) WITH ORDINALITY` + `LEFT JOIN`, so every stage appears in order, even at 0 |
| Published deadlines in the next 8 weeks | `generate_series` over weeks + the `v_opportunities_public` view |
| Listings by category (open / deadline passed / draft or in review) | `count(*) FILTER (WHERE …)`: three counts in one pass |
| Most interest | `DENSE_RANK() OVER (ORDER BY saves + applications DESC)`: ties share a rank |
| Notification totals and read rate | `FILTER` aggregates |

Every chart has a **Show as table** view with the same numbers, and the colours were checked for
colour-blind separation in both light and dark mode.

## 6. API

| Method | Path | Who |
|---|---|---|
| GET | `/api/notifications?unread_only=false&limit=50` | logged in (creates due reminders first) |
| GET | `/api/notifications/unread-count` | logged in |
| POST | `/api/notifications/{id}/read` | owner only (someone else's id returns 404) |
| POST | `/api/notifications/read-all` | logged in |
| GET / PUT | `/api/notifications/preferences` | logged in |
| GET | `/api/admin/analytics` | admin |
| POST | `/api/admin/notifications/run` | admin (recorded in `audit_logs`) |

## 7. Tests

`backend/tests/test_notifications.py` has 11 tests, covering:
- login required
- one reminder per stage, even after repeated page loads
- only published, watched, due deadlines produce reminders
- saved plus tracked still gives one reminder
- submitted applications do not trigger deadline reminders
- personal target dates
- preferences (window and switch-off), with 422 for values above 90
- only the owner can mark a notification read
- admin deadline-change and archive notices, with none sent after a failed (409) save
- the admin run endpoint is idempotent and admin-only
- analytics counts change by exactly the rows a test inserts

## 8. Limits (honest)

- Notifications are in-app only. `email_notifications` exists in the schema, but nothing sends e-mail, because
  that would need a paid or external service. The UI therefore does not offer an e-mail option.
- Without a scheduler, a reminder appears the next time the student loads any page (the bell) or when an admin
  presses the button. That is enough for a local project.
- "Last day" uses a rolling 24 hours before the deadline, not the calendar day in the student's own time zone.
