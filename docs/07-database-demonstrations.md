# 07 · Database Demonstrations

Every advanced database concept in this project can be **shown live**, not just described.
Each demo is a Python script that opens real database connections, prints each step, and ends with
PASS/FAIL checks. The same checks run automatically in `pytest` (`backend/tests/test_demos.py`).

> **Honesty rule:** the results in this document's "Recorded on" boxes were measured on the machine named
> there. Run the demos yourself and compare it with **your own** output. Timings change from machine to machine.

## How to run

```powershell
cd D:\Projects\opportunityos-ai\backend
.venv\Scripts\activate
python -m app.demos                 # list the demos
python -m app.demos transactions    # run one
python -m app.demos all             # run all five, then a PASS/FAIL summary
```

Requirements: Docker database running (`docker compose up -d`), migrations applied (`alembic upgrade head`) and
seed data loaded (`python -m app.seed`).

**Do the demos change my data?** No.
* Demo 1 runs inside one transaction that is rolled back.
* Demo 2 creates a temporary *draft* listing and deletes it again.
* Demos 2–5 create helper tables in a separate `demo` schema and drop them at the end.

`tests/test_demos.py` checks that the number of opportunities and applications is the same before and after
each demo, and that the `demo` schema is left empty.

---

## Demo 1 · Atomicity (ROLLBACK and SAVEPOINT): `transactions`

**Story.** A student starts an application, which takes three writes:
1. `INSERT` the application
2. `INSERT` a history event
3. `UPDATE` the status to `accepted`

The third write breaks the CHECK constraint `submitted_before_outcome`, because you cannot be accepted
before you submit.

**What it proves**

| Check | Meaning |
|---|---|
| `failed_transaction_left_nothing` | After the error and ROLLBACK, the application row **and** its event are both gone. |
| `savepoint_kept_earlier_work` | `ROLLBACK TO SAVEPOINT` undoes only the failed task insert. The application before it is kept. |
| `database_unchanged_after_demo` | The outer transaction is rolled back, so the database is exactly as before. |

**Where the app uses it.** `app/services/application_service.py` wraps every write in
`try: ... db.commit() except: db.rollback()`. The test
`test_failure_mid_transaction_rolls_everything_back` simulates a crash after the UPDATE and the event INSERT
(while writing the audit log) and checks that nothing was saved.

**In one line:** *"Atomicity means all or nothing. A status change writes three rows. If any one fails, PostgreSQL
undoes the others, so the history can never say 'submitted' while the application says 'planning'."*

---

## Demo 2 · Concurrency control: `concurrency`

### 2.1 Optimistic locking: Admin A / Admin B
Both admins open the same listing at **version 1**.
* A saves with `UPDATE ... WHERE id = :id AND version = 1`. One row is updated, and the version becomes 2.
* B saves with the same `WHERE version = 1`. **Zero rows** are updated. That means a conflict: B is told
  to reload instead of silently overwriting A.
* B reloads, sees A's text at version 2, and retries successfully.

The application command center uses exactly this. The API answers **409 Conflict**, which you can see in the
browser by opening one application in two tabs.

### 2.2 The lost-update problem, and two fixes
A workshop has one seat left, and two students book at the same moment.

| Approach | Result |
|---|---|
| Naive: read `seats_left`, then write `seats_left - 1` | **2 bookings for 1 seat** (the anomaly is reproduced) |
| Pessimistic: `SELECT ... FOR UPDATE` | B is blocked (`55P03 lock_not_available` with NOWAIT; without NOWAIT it waits), then sees 0 seats. 1 booking. |
| Atomic: `UPDATE ... SET seats_left = seats_left - 1 WHERE seats_left > 0 RETURNING` | B's UPDATE matches 0 rows. 1 booking. |

**Optimistic vs pessimistic:**
* Optimistic is good when conflicts are rare and users think for a long time between reading and saving
  (editing forms). No lock is held while a person types.
* Pessimistic is good for short, hot sections where conflicts are likely.

---

## Demo 3 · Isolation levels: `isolation`

| Step | Level | What happens | Anomaly |
|---|---|---|---|
| 3a | READ COMMITTED | A reads 5, B commits 3, A reads **3** in the same transaction | non-repeatable read |
| 3b | REPEATABLE READ | A reads 5, B commits 3, A still reads **5** (snapshot) | prevented |
| 3c | REPEATABLE READ | A tries to update a row B changed → **ERROR 40001** | lost update prevented |
| 3d | REPEATABLE READ | Write skew: two reviewers each see "2 on duty" and both leave → **0 on duty** | write skew allowed |
| 3e | SERIALIZABLE | Same story → second COMMIT fails with **40001**, 1 reviewer stays | prevented |

**Why the app runs on READ COMMITTED.** Transactions are short, and every risky write is protected
explicitly:
* a CHECK or UNIQUE constraint, or
* a version check (optimistic locking), or
* an atomic conditional UPDATE / `ON CONFLICT`.

SERIALIZABLE would make every transaction need retry logic for error 40001.

---

## Demo 4 · Indexes and EXPLAIN ANALYZE: `indexes`

The real database has only 12 sample listings. With so few rows, PostgreSQL correctly uses a sequential scan,
and indexes make no visible difference.

So the demo builds `demo.bench_opportunities`:
* 200,000 generated rows, identical on every machine because of `setseed(0.42)`
* about 20% published, 10% draft, 70% archived

It runs three queries five times **without** indexes, adds the same kinds of index the real schema uses, and runs
them again. It shows the median time and the scan type each time.

| Query | Index added | Same idea in the real schema |
|---|---|---|
| Q1 published listings with a deadline in the next 14 days | partial B-tree `(deadline_at) WHERE status = 'published'` | `ix_opportunities_published_deadline` |
| Q2 full-text search "robotics fellowship" | GIN on `search_vector` | `ix_opportunities_search_vector` |
| Q3 open one listing by slug | unique B-tree on `slug` | `uq_opportunities_slug` |

> **Recorded on:** Windows test PC (Windows, PostgreSQL 17.12 in Docker, 200,000 rows, median of 5 runs, 2026-12-17).
>
> | query | before | after | speed-up | plan after |
> |---|---|---|---|---|
> | Q1 | Seq Scan, 44.04 ms | 0.09 ms | 518x | Index Scan using `bench_published_deadline` (partial B-tree) |
> | Q2 | Seq Scan, 51.26 ms | 11.11 ms | 5x | Bitmap Index Scan on `bench_search_vector` (GIN) + Bitmap Heap Scan |
> | Q3 | Seq Scan, 37.46 ms | 0.10 ms | 367x | Index Scan using `bench_slug` (unique B-tree) |
>
> Index build time: partial B-tree 0.12 s, GIN 3.40 s, unique B-tree 1.36 s.
> Index sizes: primary key 4,408 kB, partial deadline 896 kB, GIN 13 MB, slug 6,184 kB.
> All five demos: **32 passed, 0 failed**. (Phase 10 added a sixth demo, `notifications`, with 6 more checks, so `all` now expects **38 passed**. See docs/11.)
>
> For comparison, Claude's sandbox (PostgreSQL 16) measured Q1 14.7 → 0.02 ms, Q2 14.5 → 3.4 ms,
> Q3 10.8 → 0.01 ms. The absolute times differ by machine; the plan change (Seq Scan → Index Scan) is the same.

**How to read it (explained):**
* Q2 improves less than Q1 and Q3 because 3,260 rows match, and they all still have to be read and counted.
  An index helps most when a query needs **few** rows.
* The partial index is smaller (896 kB vs 4.4 MB for the primary key) because it stores only published rows.
* Every index costs disk space and makes INSERT/UPDATE slightly slower. The demo prints index sizes to show
  this trade-off.

Options:
* `python -m app.demos indexes --rows 500000` uses a bigger table.
* `--keep` leaves the table in place so you can run your own `EXPLAIN ANALYZE` in psql.

---

## Demo 5 · Advanced SQL: `advanced`

| # | Technique | Question it answers |
|---|---|---|
| 5.1 | Window functions `RANK() OVER (PARTITION BY ...)` | Which listing in each category closes first? |
| 5.2 | Recursive CTE `WITH RECURSIVE` | The category tree with depth and path |
| 5.3 | `CROSS JOIN LATERAL` | The two soonest open listings per top-level category |
| 5.4 | `GROUP BY ROLLUP` + `GROUPING()` | Counts per category and funding type, with subtotals and a total |
| 5.5 | Anti-join `NOT EXISTS` | Listings with no structured eligibility rules (for admin review) |
| 5.6 | `CASE` buckets + `count(*) FILTER (WHERE ...)` | How urgent are open listings? |
| 5.7 | JSONB operators `?` and `->>` | What happened, from the append-only audit log |
| 5.8 | Materialized view + `REFRESH` | Pre-computed country statistics (fast reads, can be stale) |

The query text is in `backend/app/demos/advanced_sql.py`, and you can paste any query into psql:

```powershell
docker exec -it opportunityos-db psql -U opportunityos -d opportunityos
```

---

## Backup and restore

| Script | What it does | Changes data? |
|---|---|---|
| `scripts\backup.ps1` | Runs `pg_dump --format=custom` inside the container and saves `database\backups\opportunityos_<date>_<time>.dump` | No (read only) |
| `scripts\restore-test.ps1` | Restores the newest backup into a **separate** database `opportunityos_restore_test`, compares row counts of 14 tables, then drops the test database | Only the test database |

```powershell
cd D:\Projects\opportunityos-ai
powershell -ExecutionPolicy Bypass -File scripts\backup.ps1
powershell -ExecutionPolicy Bypass -File scripts\restore-test.ps1
```

`-ExecutionPolicy Bypass` applies to this one command only. It does not change your Windows settings.

`database/backups/` is in `.gitignore`, so dumps (which contain password hashes) are never pushed to GitHub.

**A backup you have never restored is not a backup.** That is why the second script exists.

> **Tested on:** Windows test PC (Windows PowerShell, Docker, PostgreSQL 17.12, 2026-12-17).
> `backup.ps1` wrote `opportunityos_20261217_145114.dump` (106.7 KB). `restore-test.ps1` restored it into the
> test database: 14 of 14 tables had the same row count, and it printed
> `RESTORE TEST PASSED: every table has the same number of rows.`

**Real disaster recovery (only if the main database is lost).** This **replaces** the current contents of
`opportunityos` with the backup. Anything written after the backup was taken is lost.

```powershell
docker cp database\backups\<file>.dump opportunityos-db:/tmp/restore.dump
docker exec opportunityos-db sh -c 'pg_restore -U $POSTGRES_USER -d $POSTGRES_DB --clean --if-exists --no-owner /tmp/restore.dump'
```

## Demo 6 · Notifications without duplicates: `notifications`

Added in Phase 10. Two reminder generators run at the same moment. The unique index on
`notifications (user_id, dedupe_key)` blocks the second until the first commits; then it inserts nothing.
Full explanation in [11-notifications-and-analytics.md](11-notifications-and-analytics.md).

```
python -m app.demos notifications
```
