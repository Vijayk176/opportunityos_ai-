# 05 — Database Design

> Status: **Design complete (Parts 1–4). Not yet implemented.** Tables will be created with Alembic migrations in Phase 3. This document will be updated if implementation changes the design.

## 1. Design goals

1. **Integrity in the database, not only in Python.** Foreign keys, `UNIQUE`, `CHECK`, and `NOT NULL` constraints reject bad data even if an API bug lets it through.
2. **3NF by default.** Each fact is stored once. Denormalization is used only on purpose and documented (search vectors, audit snapshots).
3. **Hard facts are separate from AI guesses.** Eligibility rules are structured rows that can be checked with SQL. Embeddings are used only for *relevance*, never for *eligibility*.
4. **Every important change leaves a trail.** Application events and audit logs are written in the same transaction as the change.
5. **One database for everything.** PostgreSQL holds the relational data, full-text search vectors, and pgvector embeddings together.

## 2. Key conventions

| Convention | Choice | Why |
|---|---|---|
| Primary keys | `BIGINT GENERATED ALWAYS AS IDENTITY` (surrogate key) | Small, fast to index, simple to read in demos. Natural keys like `email` or `slug` are kept as `UNIQUE` **candidate keys**. |
| Lookup tables | `countries`, `degree_levels`, `academic_fields`, `opportunity_categories` | Avoid misspelled free text ("BSCS" vs "BS CS") and allow joins and filters. |
| Timestamps | `TIMESTAMPTZ`, stored in UTC | Deadlines from different countries compare correctly. The original deadline timezone is kept for display. |
| Status values | `TEXT` + `CHECK (status IN (...))` | Easier to change with a migration than PostgreSQL `ENUM` types, and still enforced by the database. |
| Multi-valued attributes | Separate junction tables | Required for 1NF (e.g. an opportunity accepts many degree levels). |
| Delete behaviour | `ON DELETE CASCADE` only for true "child" data (chunks, events); `RESTRICT` elsewhere | Deleting an opportunity should not silently erase students' application history. Opportunities are **archived** instead. |

## 3. Entities (27 tables)

### A. Users and personalization
| Table | Purpose |
|---|---|
| `users` | Login account: email, password hash, role (`student` / `admin`), active flag. |
| `student_profiles` | 1:1 with a student user: degree level, field, CGPA, graduation year, nationality, interests text and its embedding. |
| `user_preferences` | 1:1: notification and ranking preferences (reminder lead time, funding preference). |
| `student_preferred_countries` | Junction: which countries a student prefers (many-to-many). |
| `student_preferred_categories` | Junction: which opportunity categories a student prefers (many-to-many). |

### B. Reference (lookup) data
| Table | Purpose |
|---|---|
| `countries` | ISO 3166 alpha-2 code + name. |
| `degree_levels` | e.g. intermediate, bachelor, master, phd, with a numeric `rank` so rules like "bachelor or above" are a simple comparison. |
| `academic_fields` | e.g. Computer Science, Engineering, Business. |
| `opportunity_categories` | Scholarship, Internship, Fellowship, ... with a self-referencing `parent_id` for **subcategories**. |

### C. Opportunities and sources
| Table | Purpose |
|---|---|
| `organizations` | Providers (universities, companies, foundations). |
| `opportunities` | Central table: title, description, category, provider, country, funding type, deadline, status, verification status, `version` (for optimistic locking), full-text `search_vector`, and `embedding`. |
| `opportunity_degree_levels` | Junction: eligible degree levels (a hard requirement; no rows = not specified). |
| `opportunity_fields` | Junction: eligible academic fields (a hard requirement; no rows = not specified). |
| `opportunity_eligibility_rules` | One row per other hard rule (min CGPA, nationality, residency, age, language, ...), marked mandatory or not, with the source that supports it. |
| `eligibility_rule_countries` | Junction: the list of countries for a nationality/residency rule (e.g. "citizens of PK, BD, NP"). |
| `official_sources` | Official URLs/documents that back up an opportunity's information, with last-checked time. |
| `verification_events` | History of admin verification actions (verified, rejected, field confirmed, ...). |

### D. Documents and RAG
| Table | Purpose |
|---|---|
| `knowledge_documents` | Uploaded or approved PDFs: file metadata, SHA-256 hash (prevents duplicates), processing status, approval flag. |
| `document_chunks` | Text pieces of a document with page number, full-text vector, and pgvector `embedding`. |

### E. Applications and engagement
| Table | Purpose |
|---|---|
| `saved_opportunities` | Junction: student ↔ opportunity bookmarks. |
| `applications` | One application per (student, opportunity): status, personal deadline, notes, outcome, `version`. |
| `application_events` | Timeline: every status change or important action on an application. |
| `application_tasks` | Checklist items, including required documents (title, type, due date, done flag). |
| `reminders` | User-scheduled reminders linked to an application or opportunity. |
| `notifications` | In-app messages, with a `dedupe_key` that prevents duplicate notifications. |

### F. AI and auditing
| Table | Purpose |
|---|---|
| `ai_recommendations` | Stored recommendation results: eligibility verdict, score breakdown, explanation, model version. |
| `audit_logs` | Generic, append-only record of who changed what, when, with old/new values. |

> Changes from the master prompt's suggested list: `application_documents` is merged into `application_tasks` with `task_type = 'document'`, so a required document is simply a checklist item (one table and one UI instead of two). Lookup tables and the two preference junction tables were **added** for normalization.

## 4. Relationships and cardinality

| Relationship | Cardinality | Notes |
|---|---|---|
| users — student_profiles | 1 : 0..1 | Only students have a profile. PK of the profile = `user_id`. |
| users — user_preferences | 1 : 0..1 | Same shared-key pattern. |
| student_profiles — countries (preferred) | M : N | Through `student_preferred_countries`. |
| student_profiles — opportunity_categories (preferred) | M : N | Through `student_preferred_categories`. |
| opportunity_categories — opportunity_categories | 1 : N | `parent_id` → subcategories. |
| organizations — opportunities | 1 : N | One provider offers many opportunities. |
| opportunity_categories — opportunities | 1 : N | |
| opportunities — degree_levels | M : N | Through `opportunity_degree_levels`. |
| opportunities — academic_fields | M : N | Through `opportunity_fields`. |
| opportunities — opportunity_eligibility_rules | 1 : N | |
| opportunity_eligibility_rules — countries | M : N | Through `eligibility_rule_countries`. |
| opportunities — official_sources | 1 : N | |
| official_sources — opportunity_eligibility_rules | 1 : N (optional) | Which source supports a rule. |
| opportunities — verification_events | 1 : N | |
| opportunities — knowledge_documents | 1 : N (optional) | A document may be general (no opportunity). |
| knowledge_documents — document_chunks | 1 : N | `ON DELETE CASCADE`. |
| users — opportunities (saved) | M : N | Through `saved_opportunities`. |
| users — applications — opportunities | M : N with attributes | `applications` is an associative entity with its own data; `UNIQUE (user_id, opportunity_id)`. |
| applications — application_events | 1 : N | `ON DELETE CASCADE`. |
| applications — application_tasks | 1 : N | `ON DELETE CASCADE`. |
| users — reminders / notifications | 1 : N | |
| users — ai_recommendations | 1 : N | |
| users — audit_logs | 1 : N | `actor_user_id` may be NULL for system actions. |

## 5. ER diagram

GitHub renders this Mermaid diagram automatically. In VS Code, install the extension **"Markdown Preview Mermaid Support"** (publisher: Matt Bierner) to preview it.

```mermaid
erDiagram
    USERS ||--o| STUDENT_PROFILES : "has"
    USERS ||--o| USER_PREFERENCES : "has"
    STUDENT_PROFILES ||--o{ STUDENT_PREFERRED_COUNTRIES : "prefers"
    COUNTRIES ||--o{ STUDENT_PREFERRED_COUNTRIES : ""
    STUDENT_PROFILES ||--o{ STUDENT_PREFERRED_CATEGORIES : "prefers"
    OPPORTUNITY_CATEGORIES ||--o{ STUDENT_PREFERRED_CATEGORIES : ""
    DEGREE_LEVELS ||--o{ STUDENT_PROFILES : "current level"
    ACADEMIC_FIELDS ||--o{ STUDENT_PROFILES : "studies"

    OPPORTUNITY_CATEGORIES ||--o{ OPPORTUNITY_CATEGORIES : "parent of"
    OPPORTUNITY_CATEGORIES ||--o{ OPPORTUNITIES : "classifies"
    ORGANIZATIONS ||--o{ OPPORTUNITIES : "offers"
    COUNTRIES ||--o{ OPPORTUNITIES : "located in"
    OPPORTUNITIES ||--o{ OPPORTUNITY_DEGREE_LEVELS : "accepts"
    DEGREE_LEVELS ||--o{ OPPORTUNITY_DEGREE_LEVELS : ""
    OPPORTUNITIES ||--o{ OPPORTUNITY_FIELDS : "targets"
    ACADEMIC_FIELDS ||--o{ OPPORTUNITY_FIELDS : ""
    OPPORTUNITIES ||--o{ OPPORTUNITY_ELIGIBILITY_RULES : "requires"
    OPPORTUNITY_ELIGIBILITY_RULES ||--o{ ELIGIBILITY_RULE_COUNTRIES : "lists"
    COUNTRIES ||--o{ ELIGIBILITY_RULE_COUNTRIES : ""
    OPPORTUNITIES ||--o{ OFFICIAL_SOURCES : "backed by"
    OFFICIAL_SOURCES |o--o{ OPPORTUNITY_ELIGIBILITY_RULES : "supports"
    OPPORTUNITIES ||--o{ VERIFICATION_EVENTS : "verified by"
    USERS ||--o{ VERIFICATION_EVENTS : "admin performs"

    OPPORTUNITIES |o--o{ KNOWLEDGE_DOCUMENTS : "documented by"
    KNOWLEDGE_DOCUMENTS ||--|{ DOCUMENT_CHUNKS : "split into"

    USERS ||--o{ SAVED_OPPORTUNITIES : "saves"
    OPPORTUNITIES ||--o{ SAVED_OPPORTUNITIES : ""
    USERS ||--o{ APPLICATIONS : "applies"
    OPPORTUNITIES ||--o{ APPLICATIONS : ""
    APPLICATIONS ||--o{ APPLICATION_EVENTS : "history"
    APPLICATIONS ||--o{ APPLICATION_TASKS : "checklist"
    USERS ||--o{ REMINDERS : "sets"
    APPLICATIONS |o--o{ REMINDERS : "about"
    USERS ||--o{ NOTIFICATIONS : "receives"
    USERS ||--o{ AI_RECOMMENDATIONS : "gets"
    OPPORTUNITIES ||--o{ AI_RECOMMENDATIONS : ""
    USERS |o--o{ AUDIT_LOGS : "acts in"
```

**Reading the crow's-foot symbols:** `||` = exactly one, `o|` = zero or one, `o{` = zero or many, `|{` = one or many.

## 6. Key design decisions

1. **Why eligibility rules are rows, not columns.** Degree levels and fields are already stored in their junction tables, so the rules table never repeats them (no duplicated facts). Each opportunity has a different set of other requirements. One row per rule (`rule_type`, `operator`, value, `is_mandatory`, `source_id`) avoids dozens of mostly-NULL columns, lets each rule cite its source, and lets the engine report *which* rule passed, failed, or is unknown.
2. **Why `applications` has `UNIQUE (user_id, opportunity_id)`.** A student cannot accidentally create two applications for the same opportunity. The database enforces it even if two requests arrive at the same moment.
3. **Why opportunities are archived, not deleted.** Students' application history references them. `ON DELETE RESTRICT` plus a `status = 'archived'` value preserves history.
4. **Why a `version` column on `opportunities` and `applications`.** It enables optimistic concurrency control: an update succeeds only if the version is unchanged since it was read (demo in Phase 7).
5. **Why `audit_logs` stores JSONB snapshots.** It is a deliberate, documented denormalization: an audit trail must show the values *as they were*, even if the referenced rows change later.
6. **Why the embedding is stored with the opportunity and with chunks, but never used for eligibility.** Similarity measures "talks about similar topics", not "you qualify".


---

# Part 2 — Data Dictionary

**Legend.** PK = primary key · FK = foreign key · UQ = unique · NN = NOT NULL · `now()` = current timestamp.
`id` in every table below means `BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY` unless stated otherwise.
Every table with `updated_at` gets a shared trigger `set_updated_at()` that sets it automatically on each UPDATE (Part 4).

> **Embedding dimension.** `VECTOR(384)` is a placeholder that matches common small sentence-transformer models. The exact model and dimension are verified in Phase 8 before the vector columns are migrated.

## A. Users and personalization

### `users`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | BIGINT identity | PK | |
| email | VARCHAR(254) | NN; **UQ index on `lower(email)`** | Case-insensitive uniqueness: `Ali@x.com` = `ali@x.com`. Candidate key. |
| password_hash | TEXT | NN | Argon2/bcrypt hash only. Plaintext is never stored. |
| full_name | VARCHAR(120) | NN | |
| role | TEXT | NN, DEFAULT `'student'`, CHECK IN (`student`,`admin`) | |
| is_active | BOOLEAN | NN, DEFAULT true | Deactivate instead of delete. |
| last_login_at | TIMESTAMPTZ | NULL | |
| created_at / updated_at | TIMESTAMPTZ | NN, DEFAULT `now()` | |

### `student_profiles`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| user_id | BIGINT | **PK and FK → users(id) ON DELETE CASCADE** | Shared primary key enforces 1:1. |
| degree_level_code | TEXT | FK → degree_levels(code), NULL | Current or completed level. |
| academic_field_id | BIGINT | FK → academic_fields(id), NULL | |
| institution_name | VARCHAR(200) | NULL | |
| cgpa | NUMERIC(4,2) | NULL; CHECK `cgpa >= 0 AND cgpa <= cgpa_scale` | NULL = unknown, which is **not** the same as 0. |
| cgpa_scale | NUMERIC(4,2) | NN, DEFAULT 4.00, CHECK IN (4.00, 5.00, 10.00) | Lets the engine compare CGPAs on different scales. |
| graduation_year | SMALLINT | NULL; CHECK BETWEEN 1990 AND 2100 | |
| nationality_code | CHAR(2) | FK → countries(code), NULL | |
| residence_country_code | CHAR(2) | FK → countries(code), NULL | |
| interests_text | TEXT | NULL | Career/research interests in the student's own words. |
| interests_embedding | VECTOR(384) | NULL | Derived from `interests_text`. |
| updated_at | TIMESTAMPTZ | NN, DEFAULT `now()` | |

### `user_preferences`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| user_id | BIGINT | PK, FK → users(id) ON DELETE CASCADE | 1:1 |
| funding_preference | TEXT | NN, DEFAULT `'any'`, CHECK IN (`any`,`fully_funded`,`partially_funded`) | Used in ranking, not eligibility. |
| preferred_language | VARCHAR(10) | NULL | e.g. `en`, `ur`. |
| reminder_days_before | SMALLINT | NN, DEFAULT 7, CHECK BETWEEN 0 AND 90 | Deadline alert lead time. |
| in_app_notifications | BOOLEAN | NN, DEFAULT true | |
| email_notifications | BOOLEAN | NN, DEFAULT false | Optional feature. |
| updated_at | TIMESTAMPTZ | NN, DEFAULT `now()` | |

### `student_preferred_countries`
| Column | Type | Constraints |
|---|---|---|
| user_id | BIGINT | FK → student_profiles(user_id) ON DELETE CASCADE |
| country_code | CHAR(2) | FK → countries(code) |
| | | **PK (user_id, country_code)** (composite key: no duplicates) |

### `student_preferred_categories`
| Column | Type | Constraints |
|---|---|---|
| user_id | BIGINT | FK → student_profiles(user_id) ON DELETE CASCADE |
| category_id | BIGINT | FK → opportunity_categories(id) |
| | | **PK (user_id, category_id)** |

## B. Reference data

### `countries`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| code | CHAR(2) | PK; CHECK `code ~ '^[A-Z]{2}$'` | ISO 3166-1 alpha-2 (natural key). |
| name | VARCHAR(100) | NN, UQ | |

### `degree_levels`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| code | TEXT | PK | `matric`, `intermediate`, `bachelor`, `master`, `phd`, `postdoc` |
| name | VARCHAR(50) | NN, UQ | Display name. |
| rank | SMALLINT | NN, UQ, CHECK > 0 | Ordering: bachelor (3) < master (4). Lets the engine answer "bachelor or above". |

### `academic_fields`
| Column | Type | Constraints |
|---|---|---|
| id | BIGINT identity | PK |
| name | VARCHAR(120) | NN, UQ |
| slug | VARCHAR(140) | NN, UQ |

### `opportunity_categories`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | BIGINT identity | PK | |
| parent_id | BIGINT | FK → opportunity_categories(id) ON DELETE RESTRICT, NULL; CHECK `parent_id <> id` | NULL = top-level category. |
| name | VARCHAR(80) | NN; **UQ (parent_id, name)** | |
| slug | VARCHAR(100) | NN, UQ | Used in URLs: `/opportunities/scholarships`. |
| description | TEXT | NULL | |

## C. Opportunities and sources

### `organizations`
| Column | Type | Constraints |
|---|---|---|
| id | BIGINT identity | PK |
| name | VARCHAR(200) | NN, UQ |
| org_type | TEXT | NN, CHECK IN (`university`,`company`,`government`,`ngo`,`foundation`,`international_org`,`other`) |
| country_code | CHAR(2) | FK → countries(code), NULL |
| website_url | TEXT | NULL; CHECK `website_url ~ '^https?://'` |
| created_at / updated_at | TIMESTAMPTZ | NN, DEFAULT `now()` |

### `opportunities`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | BIGINT identity | PK | |
| title | VARCHAR(250) | NN | |
| slug | VARCHAR(270) | NN, UQ | Candidate key, used in URLs. |
| summary | VARCHAR(500) | NULL | Card text. |
| description | TEXT | NN | |
| category_id | BIGINT | NN, FK → opportunity_categories(id) ON DELETE RESTRICT | Points to a category or subcategory. |
| organization_id | BIGINT | NN, FK → organizations(id) ON DELETE RESTRICT | |
| country_code | CHAR(2) | FK → countries(code), NULL | Where it takes place. NULL = multiple countries or online. |
| location_text | VARCHAR(200) | NULL | e.g. "Berlin, Germany". |
| is_remote | BOOLEAN | NN, DEFAULT false | |
| funding_type | TEXT | NN, DEFAULT `'unknown'`, CHECK IN (`fully_funded`,`partially_funded`,`unfunded`,`unknown`) | `unknown` is never shown as "funded". |
| benefits_text | TEXT | NULL | Stipend, tuition, travel, ... |
| deadline_at | TIMESTAMPTZ | NULL | Stored in UTC. NULL = no fixed deadline/unknown. |
| deadline_timezone | TEXT | NULL | IANA name from the official source, e.g. `Europe/Berlin`. |
| is_rolling | BOOLEAN | NN, DEFAULT false | Rolling admissions. |
| application_url | TEXT | NN; CHECK `~ '^https?://'` | |
| status | TEXT | NN, DEFAULT `'draft'`, CHECK IN (`draft`,`under_review`,`published`,`archived`) | **"Expired" is not stored.** It is derived from `deadline_at < now()` (see note below). |
| verification_status | TEXT | NN, DEFAULT `'unverified'`, CHECK IN (`unverified`,`verified`,`needs_review`) | Set only by an admin action, never by AI. |
| last_verified_at | TIMESTAMPTZ | NULL; CHECK `verification_status <> 'verified' OR last_verified_at IS NOT NULL` | "Verified" always has a timestamp. |
| is_sample_data | BOOLEAN | NN, DEFAULT false | Seed/demo rows are clearly labelled in the UI. |
| version | INTEGER | NN, DEFAULT 1, CHECK ≥ 1 | Optimistic concurrency control. |
| search_vector | TSVECTOR | **GENERATED ALWAYS AS (...) STORED** | Weighted: title (A), summary (B), description (C). Always in sync. |
| embedding | VECTOR(384) | NULL | Semantic relevance only. |
| embedding_model | VARCHAR(100) | NULL | Which model produced it, so stale vectors can be detected. |
| created_by | BIGINT | FK → users(id) ON DELETE SET NULL, NULL | |
| published_at | TIMESTAMPTZ | NULL; CHECK `status <> 'published' OR published_at IS NOT NULL` | |
| created_at / updated_at | TIMESTAMPTZ | NN, DEFAULT `now()` | |

> **Why "expired" is derived, not stored.** If we stored `status = 'expired'`, it would become wrong the moment a deadline passed until some job updated it, giving two sources of truth. Instead a view (`v_opportunities_public`, Part 4) computes `is_expired = deadline_at IS NOT NULL AND deadline_at < now() AND NOT is_rolling`. Admins can still **archive** a listing manually.

### `opportunity_degree_levels`
| Column | Type | Constraints |
|---|---|---|
| opportunity_id | BIGINT | FK → opportunities(id) ON DELETE CASCADE |
| degree_level_code | TEXT | FK → degree_levels(code) |
| | | **PK (opportunity_id, degree_level_code)** |

### `opportunity_fields`
| Column | Type | Constraints |
|---|---|---|
| opportunity_id | BIGINT | FK → opportunities(id) ON DELETE CASCADE |
| field_id | BIGINT | FK → academic_fields(id) |
| | | **PK (opportunity_id, field_id)** |

### `opportunity_eligibility_rules`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | BIGINT identity | PK | |
| opportunity_id | BIGINT | NN, FK → opportunities(id) ON DELETE CASCADE | |
| rule_type | TEXT | NN, CHECK IN (`min_cgpa`,`nationality`,`residency`,`max_age`,`language`,`work_experience`,`other`) | Degree level and field are **not** here (they live in their junction tables). |
| operator | TEXT | NN, CHECK IN (`gte`,`lte`,`in`,`not_in`,`text`) | `text` = can't be checked automatically, so the result is always "verify manually". |
| value_numeric | NUMERIC(6,2) | NULL | e.g. 3.00 for min CGPA, 35 for max age. |
| value_scale | NUMERIC(4,2) | NULL | CGPA scale of `value_numeric` (e.g. 4.00). |
| value_text | TEXT | NULL | e.g. "IELTS 6.5 or equivalent". |
| is_mandatory | BOOLEAN | NN, DEFAULT true | Failing a mandatory rule → "Does not meet requirements", regardless of AI score. |
| description | TEXT | NN | Human-readable sentence shown to students. |
| source_id | BIGINT | FK → official_sources(id) ON DELETE SET NULL, NULL | Evidence for the rule. |
| created_at / updated_at | TIMESTAMPTZ | NN, DEFAULT `now()` | |
| | | CHECK `rule_type <> 'min_cgpa' OR (value_numeric IS NOT NULL AND value_scale IS NOT NULL AND operator = 'gte')` | A CGPA rule must have a number, a scale and `gte`. |
| | | CHECK `rule_type NOT IN ('nationality','residency') OR operator IN ('in','not_in')` | Country rules use the country list. |

### `eligibility_rule_countries`
| Column | Type | Constraints |
|---|---|---|
| rule_id | BIGINT | FK → opportunity_eligibility_rules(id) ON DELETE CASCADE |
| country_code | CHAR(2) | FK → countries(code) |
| | | **PK (rule_id, country_code)** |

### `official_sources`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | BIGINT identity | PK | |
| opportunity_id | BIGINT | NN, FK → opportunities(id) ON DELETE CASCADE | |
| url | TEXT | NN; CHECK `~ '^https?://'`; **UQ (opportunity_id, url)** | |
| source_type | TEXT | NN, CHECK IN (`official_webpage`,`official_pdf`,`announcement`,`other`) | |
| title | VARCHAR(250) | NULL | |
| is_primary | BOOLEAN | NN, DEFAULT false | **Partial unique index**: `UNIQUE (opportunity_id) WHERE is_primary` → at most one primary source per opportunity. |
| last_checked_at | TIMESTAMPTZ | NULL | When an admin last opened and checked it. |
| created_at | TIMESTAMPTZ | NN, DEFAULT `now()` | |

### `verification_events`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | BIGINT identity | PK | |
| opportunity_id | BIGINT | NN, FK → opportunities(id) ON DELETE RESTRICT | History must survive. |
| admin_user_id | BIGINT | NN, FK → users(id) ON DELETE RESTRICT | |
| action | TEXT | NN, CHECK IN (`verified`,`marked_needs_review`,`unverified`,`field_confirmed`,`field_rejected`,`source_checked`) | |
| field_name | VARCHAR(100) | NULL | For field-level confirmations (e.g. AI-extracted min CGPA). |
| old_value / new_value | TEXT | NULL | |
| source_id | BIGINT | FK → official_sources(id) ON DELETE SET NULL, NULL | Evidence used. |
| note | TEXT | NULL | |
| created_at | TIMESTAMPTZ | NN, DEFAULT `now()` | |

## D. Documents and RAG

### `knowledge_documents`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | BIGINT identity | PK | |
| opportunity_id | BIGINT | FK → opportunities(id) ON DELETE SET NULL, NULL | |
| official_source_id | BIGINT | FK → official_sources(id) ON DELETE SET NULL, NULL | |
| uploaded_by | BIGINT | NN, FK → users(id) ON DELETE RESTRICT | Admin uploads in the first version. |
| original_filename | VARCHAR(255) | NN | Shown in citations. Never used as a filesystem path. |
| storage_path | TEXT | NN, UQ | Server-generated random name. |
| mime_type | TEXT | NN, CHECK `= 'application/pdf'` | Verified from file content, not only the extension. |
| file_size_bytes | BIGINT | NN, CHECK `> 0 AND <= 10485760` | 10 MB limit. |
| sha256 | CHAR(64) | NN, UQ | Same file can't be ingested twice. |
| page_count | INTEGER | NULL, CHECK ≥ 0 | |
| processing_status | TEXT | NN, DEFAULT `'uploaded'`, CHECK IN (`uploaded`,`processing`,`ready`,`failed`) | |
| error_message | TEXT | NULL | |
| review_status | TEXT | NN, DEFAULT `'pending'`, CHECK IN (`pending`,`approved`,`rejected`) | Only `approved` + `ready` documents are used by the assistant. |
| reviewed_by | BIGINT | FK → users(id), NULL | |
| reviewed_at | TIMESTAMPTZ | NULL | |
| created_at / updated_at | TIMESTAMPTZ | NN, DEFAULT `now()` | |

### `document_chunks`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | BIGINT identity | PK | |
| document_id | BIGINT | NN, FK → knowledge_documents(id) **ON DELETE CASCADE** | Chunks have no meaning without their document. |
| chunk_index | INTEGER | NN, CHECK ≥ 0; **UQ (document_id, chunk_index)** | Order within the document. |
| page_number | INTEGER | NN, CHECK ≥ 1 | For citations. |
| content | TEXT | NN | |
| char_count | INTEGER | NN, CHECK > 0 | |
| content_tsv | TSVECTOR | GENERATED ALWAYS AS (`to_tsvector('english', content)`) STORED | Keyword half of hybrid retrieval. |
| embedding | VECTOR(384) | NULL | Semantic half of hybrid retrieval. |
| created_at | TIMESTAMPTZ | NN, DEFAULT `now()` | |

## E. Applications and engagement

### `saved_opportunities`
| Column | Type | Constraints |
|---|---|---|
| user_id | BIGINT | FK → users(id) ON DELETE CASCADE |
| opportunity_id | BIGINT | FK → opportunities(id) ON DELETE RESTRICT |
| saved_at | TIMESTAMPTZ | NN, DEFAULT `now()` |
| | | **PK (user_id, opportunity_id)** |

### `applications`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | BIGINT identity | PK | |
| user_id | BIGINT | NN, FK → users(id) ON DELETE RESTRICT | |
| opportunity_id | BIGINT | NN, FK → opportunities(id) ON DELETE RESTRICT | |
| | | **UQ (user_id, opportunity_id)** | One application per student per opportunity. |
| status | TEXT | NN, DEFAULT `'interested'`, CHECK IN (`interested`,`planning`,`in_progress`,`submitted`,`interview`,`accepted`,`rejected`,`withdrawn`) | Accepted/rejected/withdrawn **are** the outcome, so there is no separate outcome column (no duplicated fact). |
| personal_deadline | DATE | NULL | Student's own target date. |
| notes | TEXT | NULL | |
| outcome_note | TEXT | NULL | e.g. feedback received. |
| submitted_at | TIMESTAMPTZ | NULL; CHECK `status NOT IN ('submitted','interview','accepted','rejected') OR submitted_at IS NOT NULL` | Can't be accepted without having submitted. |
| version | INTEGER | NN, DEFAULT 1, CHECK ≥ 1 | Optimistic concurrency (e.g. two browser tabs). |
| created_at / updated_at | TIMESTAMPTZ | NN, DEFAULT `now()` | |

### `application_events`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | BIGINT identity | PK | |
| application_id | BIGINT | NN, FK → applications(id) ON DELETE CASCADE | |
| event_type | TEXT | NN, CHECK IN (`created`,`status_changed`,`note_updated`,`task_added`,`task_completed`,`deadline_changed`) | |
| from_status / to_status | TEXT | NULL | |
| | | CHECK `event_type <> 'status_changed' OR (from_status IS NOT NULL AND to_status IS NOT NULL AND from_status <> to_status)` | A status-change event must record a real change. |
| actor_user_id | BIGINT | FK → users(id) ON DELETE SET NULL, NULL | |
| message | TEXT | NULL | |
| created_at | TIMESTAMPTZ | NN, DEFAULT `now()` | |

### `application_tasks`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | BIGINT identity | PK | |
| application_id | BIGINT | NN, FK → applications(id) ON DELETE CASCADE | |
| title | VARCHAR(200) | NN | e.g. "Two recommendation letters". |
| task_type | TEXT | NN, DEFAULT `'task'`, CHECK IN (`task`,`document`) | `document` = required document checklist item. |
| is_required | BOOLEAN | NN, DEFAULT true | |
| due_date | DATE | NULL | |
| is_done | BOOLEAN | NN, DEFAULT false | |
| completed_at | TIMESTAMPTZ | NULL; CHECK `is_done = (completed_at IS NOT NULL)` | The two columns can never disagree. |
| sort_order | INTEGER | NN, DEFAULT 0 | |
| created_at / updated_at | TIMESTAMPTZ | NN, DEFAULT `now()` | |

### `reminders`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | BIGINT identity | PK | |
| user_id | BIGINT | NN, FK → users(id) ON DELETE CASCADE | |
| application_id | BIGINT | FK → applications(id) ON DELETE CASCADE, NULL | |
| opportunity_id | BIGINT | FK → opportunities(id) ON DELETE CASCADE, NULL | |
| | | CHECK `num_nonnulls(application_id, opportunity_id) <= 1` | About one thing at most (or a general reminder). |
| remind_at | TIMESTAMPTZ | NN | |
| message | VARCHAR(300) | NN | |
| status | TEXT | NN, DEFAULT `'pending'`, CHECK IN (`pending`,`sent`,`cancelled`) | |
| sent_at | TIMESTAMPTZ | NULL; CHECK `status <> 'sent' OR sent_at IS NOT NULL` | |
| created_at | TIMESTAMPTZ | NN, DEFAULT `now()` | |

### `notifications`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | BIGINT identity | PK | |
| user_id | BIGINT | NN, FK → users(id) ON DELETE CASCADE | |
| type | TEXT | NN, CHECK IN (`deadline_upcoming`,`reminder`,`status_changed`,`system`) | |
| title | VARCHAR(200) | NN | |
| body | TEXT | NULL | |
| link_path | VARCHAR(300) | NULL | Relative app path, e.g. `/applications/12`. |
| dedupe_key | VARCHAR(200) | NULL; **UQ (user_id, dedupe_key)** | e.g. `deadline:opp42:7d`. A second insert with the same key fails → no duplicate notifications, even if the job runs twice. |
| is_read | BOOLEAN | NN, DEFAULT false | |
| read_at | TIMESTAMPTZ | NULL | |
| created_at | TIMESTAMPTZ | NN, DEFAULT `now()` | |

## F. AI and auditing

### `ai_recommendations`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | BIGINT identity | PK | |
| user_id | BIGINT | NN, FK → users(id) ON DELETE CASCADE | |
| opportunity_id | BIGINT | NN, FK → opportunities(id) ON DELETE CASCADE | |
| | | **UQ (user_id, opportunity_id)** | Latest result per pair (upsert). |
| eligibility_status | TEXT | NN, CHECK IN (`appears_eligible`,`verification_required`,`not_eligible`,`insufficient_information`) | From the rule engine, **never** from similarity. |
| total_score | NUMERIC(5,4) | NN, CHECK BETWEEN 0 AND 1 | Ranking score. |
| score_breakdown | JSONB | NN | e.g. `{"semantic":0.71,"keyword":0.40,"preference":1.0,"urgency":0.6}` |
| explanation | JSONB | NN | Satisfied / failed / unknown rules with source IDs. |
| algorithm_version | VARCHAR(50) | NN | So results can be traced to a scoring formula. |
| generated_at | TIMESTAMPTZ | NN, DEFAULT `now()` | |

> This table is a **cache of derived data** (controlled denormalization): every value can be recomputed from the other tables. It exists so recommendations load quickly and can be explained later.

### `audit_logs`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | BIGINT identity | PK | |
| actor_user_id | BIGINT | FK → users(id) ON DELETE SET NULL, NULL | NULL = system/background job. |
| action | VARCHAR(50) | NN | `create`, `update`, `status_change`, `publish`, `login`, ... |
| entity_type | VARCHAR(50) | NN | e.g. `application`, `opportunity`. |
| entity_id | BIGINT | NN | **Not a FK** on purpose: one log table covers many entity types (polymorphic reference). |
| old_data / new_data | JSONB | NULL | Snapshot of changed values; never passwords or tokens. |
| created_at | TIMESTAMPTZ | NN, DEFAULT `now()` | |

> **Append-only.** A trigger will reject `UPDATE` and `DELETE` on `audit_logs` (Part 4), so even a buggy API cannot rewrite history.

---

# Part 3 — Normalization Analysis

## 3.1 Keys

| Table | Primary key | Other candidate keys |
|---|---|---|
| users | id | lower(email) |
| opportunities | id | slug |
| applications | id | (user_id, opportunity_id) |
| countries | code | name |
| degree_levels | code | name, rank |
| opportunity_categories | id | slug; (parent_id, name) |
| document_chunks | id | (document_id, chunk_index) |
| knowledge_documents | id | sha256; storage_path |
| saved_opportunities | (user_id, opportunity_id) | — |
| ai_recommendations | id | (user_id, opportunity_id) |

**Why surrogate keys if natural candidate keys exist?** Emails and slugs can change. A surrogate `id` never changes, so foreign keys stay stable and small. The natural keys are still protected with `UNIQUE`.

## 3.2 Functional dependencies (examples from our schema)

- `users.id → email, password_hash, full_name, role, is_active`
- `lower(email) → id` (candidate key)
- `opportunities.id → title, slug, description, category_id, organization_id, deadline_at, status, version, ...`
- `organization_id → organization name, org_type, website_url` (this is **why** these live in `organizations`, not in `opportunities`)
- `degree_level_code → name, rank`
- `(user_id, opportunity_id) → applications.id, status, personal_deadline, notes, ...`
- `document_id, chunk_index → page_number, content`

## 3.3 First Normal Form (1NF): atomic values, no repeating groups

| Tempting un-normalized design | Problem | Our design |
|---|---|---|
| `opportunities.degree_levels = 'BS, MS'` | Not atomic; no FK; `LIKE '%BS%'` matches "MBS" | `opportunity_degree_levels` junction table |
| `student_profiles.preferred_countries = 'DE, TR, CN'` | Same problems | `student_preferred_countries` |
| A nationality rule with `countries = 'PK,BD,NP'` | Can't join or validate country codes | `eligibility_rule_countries` |
| `applications.doc1, doc2, doc3` columns | Repeating group, fixed limit | `application_tasks` rows |

## 3.4 Second Normal Form (2NF): no partial dependency on part of a composite key

2NF only matters for **composite** (candidate) keys.

- `saved_opportunities (user_id, opportunity_id, saved_at)`: `saved_at` depends on the *whole* pair (when *this* user saved *this* opportunity). ✅
- Violation we avoid: if `applications` (candidate key `user_id, opportunity_id`) also stored `opportunity_title`, the title would depend only on `opportunity_id`, which is just *part* of the key. That is a partial dependency, so the title would be repeated for every applicant and could become inconsistent. ✅ We store only `opportunity_id` and join.
- Junction tables (`opportunity_fields`, ...) have no non-key columns, so they are trivially 2NF.

## 3.5 Third Normal Form (3NF): no transitive dependency

A non-key column must depend on the key, not on another non-key column.

- `opportunities.id → organization_id → organization.website_url`. If `opportunities` stored `organization_website`, that would be a **transitive dependency**. We keep it in `organizations`. ✅
- `student_profiles.user_id → degree_level_code → rank`. `rank` is stored only in `degree_levels`. ✅
- `opportunities.country_code` vs `organizations.country_code`: **not** a transitive dependency, because an opportunity can take place in a different country from its provider (e.g. a German foundation funding study in Turkey). These are two different facts.
- `applications.status` implies the outcome (accepted/rejected/withdrawn), so a separate `outcome` column would duplicate a fact. We don't have one. ✅

Most tables are also in **BCNF**: every determinant is a candidate key.

## 3.6 Controlled denormalization (deliberate and documented)

| Item | Why we accept it | How consistency is protected |
|---|---|---|
| `opportunities.search_vector`, `document_chunks.content_tsv` | Full-text search needs a precomputed `tsvector` to be fast with a GIN index | `GENERATED ALWAYS ... STORED`: PostgreSQL recomputes it on every write; nobody can edit it by hand |
| `embedding` columns | Recomputing embeddings per query is far too slow | `embedding_model` column records which model produced it; re-embed when the model or text changes |
| `ai_recommendations` | Cache of derived results for fast loading and later explanation | Recomputable; `algorithm_version` + `generated_at` show its age |
| `audit_logs.old_data / new_data` (JSONB) | An audit trail must show values **as they were**, not as they are now | Append-only trigger; never updated |
| `notifications.title / body` | A notification is a message sent at a point in time | Treated as a historical record |

---

# Part 4 — Indexes, Transactions, Concurrency and Vector Design

## 4.1 Indexing strategy

PostgreSQL automatically indexes **primary keys and UNIQUE constraints**, but **not foreign keys**. FK columns that are used in joins or lookups need explicit indexes.

| Index | Type | Serves |
|---|---|---|
| `opportunities (category_id)`, `(organization_id)`, `(country_code)` | B-tree | FK joins and filters |
| `opportunities (deadline_at) WHERE status = 'published'` | **Partial** B-tree | "Upcoming deadlines" on published listings only (smaller index) |
| `opportunities (status, published_at DESC)` | Composite B-tree | Admin lists, newest first |
| `opportunities USING GIN (search_vector)` | **GIN** | Full-text search with `@@` |
| `opportunities USING hnsw (embedding vector_cosine_ops)` | **HNSW** (pgvector) | Semantic similarity, `ORDER BY embedding <=> :q` |
| `document_chunks (document_id)` | B-tree | Covered by `UQ (document_id, chunk_index)` (leftmost column) |
| `document_chunks USING GIN (content_tsv)` | GIN | Keyword half of RAG retrieval |
| `document_chunks USING hnsw (embedding vector_cosine_ops)` | HNSW | Semantic half of RAG retrieval |
| `applications (user_id, status)`, `(user_id, updated_at DESC)` | Composite B-tree | Student dashboard and board |
| `applications (opportunity_id)` | B-tree | FK; "how many applied" stats |
| `application_events (application_id, created_at DESC)` | Composite B-tree | Timeline |
| `application_tasks (application_id)` | B-tree | Checklist |
| `reminders (remind_at) WHERE status = 'pending'` | Partial B-tree | Background job: "what's due now?" |
| `notifications (user_id, created_at DESC) WHERE NOT is_read` | Partial B-tree | Unread badge and list |
| `audit_logs (entity_type, entity_id, created_at DESC)` | Composite B-tree | History of one record |
| `saved_opportunities (opportunity_id)` | B-tree | Reverse lookup (PK already covers `user_id` first) |
| `opportunity_eligibility_rules (opportunity_id)`, `official_sources (opportunity_id)`, `verification_events (opportunity_id, created_at DESC)` | B-tree | FK lookups |

**Trade-offs (note).** Every index costs disk space and slows down `INSERT`/`UPDATE`/`DELETE`, because the index must be updated too. On very small tables the planner may ignore an index and do a sequential scan, which is *correct* behaviour, not a failure. For the before/after `EXPLAIN ANALYZE` demo (Phase 7), we will generate enough synthetic rows that the difference is real, and record actual measured numbers only.

**HNSW vs IVFFlat (pgvector).** HNSW gives better recall/speed trade-offs and can be built on an empty table; it uses more memory and builds more slowly. IVFFlat builds faster and uses less memory but needs data present before building (to choose its lists) and usually has lower recall. With our small dataset, HNSW is the default choice.

## 4.2 Transaction design

**Main transaction: change an application's status.** All or nothing:

```sql
BEGIN;
  -- 1. Update with optimistic version check (only the owner's application)
  UPDATE applications
     SET status = :new_status, version = version + 1, updated_at = now(),
         submitted_at = CASE WHEN :new_status = 'submitted' THEN COALESCE(submitted_at, now()) ELSE submitted_at END
   WHERE id = :app_id AND user_id = :user_id AND version = :expected_version
  RETURNING id, version;              -- 0 rows → conflict or not found → ROLLBACK, HTTP 409/404

  -- 2. Timeline event
  INSERT INTO application_events (application_id, event_type, from_status, to_status, actor_user_id)
  VALUES (:app_id, 'status_changed', :old_status, :new_status, :user_id);

  -- 3. Audit record
  INSERT INTO audit_logs (actor_user_id, action, entity_type, entity_id, old_data, new_data)
  VALUES (:user_id, 'status_change', 'application', :app_id,
          jsonb_build_object('status', :old_status), jsonb_build_object('status', :new_status));
COMMIT;
```

If step 2 or 3 fails (constraint violation, crash, lost connection), PostgreSQL **rolls back step 1 too**, so the status never changes without its history. Phase 7 includes a test that forces step 3 to fail and then proves the status is unchanged and no event row exists.

Other transactional operations: creating an application (application + `created` event + audit), publishing an opportunity (status + `published_at` + verification event + audit), document ingestion (chunks inserted together; status set to `ready` only after all chunks are stored).

| ACID property | Where it shows in OpportunityOS AI |
|---|---|
| Atomicity | Status change + event + audit commit or roll back together |
| Consistency | CHECK/FK/UNIQUE constraints reject invalid states (e.g. `accepted` without `submitted_at`) |
| Isolation | Concurrent admin edits don't see each other's uncommitted changes; version check prevents lost updates |
| Durability | Committed data survives container restarts (WAL + Docker named volume); verified by restart test in Phase 12 |

## 4.3 Concurrency control

**Chosen approach: optimistic concurrency control (OCC) with a `version` column** on `opportunities` and `applications`.

Why OCC: in a web app an admin may keep an edit form open for minutes. Holding a database lock that long (pessimistic locking) would block others and risk lock pile-ups. OCC holds no lock while the user is thinking; it checks for conflicts only at save time.

```sql
UPDATE opportunities
   SET title = :title, ..., version = version + 1, updated_at = now()
 WHERE id = :id AND version = :version_the_admin_loaded
RETURNING version;
-- 0 rows updated → someone else saved first → API returns 409 Conflict
```

Demo scenario (Phase 7, automated test + live demo):
1. Admin A loads opportunity 7 → version 4.
2. Admin B loads opportunity 7 → version 4.
3. A saves → row becomes version 5.
4. B saves with version 4 → `WHERE version = 4` matches 0 rows → **409 Conflict**; B's form shows "This listing was changed by someone else. Reload to see the latest version."
5. Result: no lost update.

**Pessimistic locking is also demonstrated** (for comparison) in a short server-side operation: `SELECT ... FROM opportunities WHERE id = :id FOR UPDATE` inside a transaction, showing a second session blocking until the first commits, and `FOR UPDATE NOWAIT` failing immediately.

## 4.4 Isolation levels: planned experiments (two `psql` sessions)

| Level | PostgreSQL behaviour | Experiment |
|---|---|---|
| Read Uncommitted | Behaves as Read Committed. **Dirty reads are never possible in PostgreSQL.** | Show that session B can't see A's uncommitted update even at this level. |
| Read Committed (default) | Each statement sees data committed before it started. Non-repeatable reads and phantoms **can** happen. | B reads an opportunity's deadline twice; A commits a change in between → B sees two different values. Same for counting published opportunities (phantom). |
| Repeatable Read | Whole transaction sees one snapshot. In PostgreSQL this also prevents phantoms. Concurrent update of the same row → `could not serialize access due to concurrent update`. | Repeat the read test → same values both times. Then both sessions update the same row → second one fails and must retry. |
| Serializable | SSI: detects dangerous patterns such as **write skew** and aborts one transaction. | Rule: "an opportunity must keep at least one official source". Two admins each delete a *different* source of an opportunity that has two. Under Repeatable Read both succeed → zero sources (write skew). Under Serializable one fails with a serialization error. |

**Lost update** is shown in Read Committed with a read-then-write pattern done in application code, then fixed with (a) the version check, (b) `SELECT ... FOR UPDATE`, or (c) Repeatable Read + retry.

## 4.5 Views, functions and triggers

| Object | Purpose |
|---|---|
| `set_updated_at()` trigger function | Sets `updated_at = now()` on every UPDATE for tables with that column |
| `prevent_audit_modification()` trigger | Raises an error on `UPDATE`/`DELETE` of `audit_logs` (append-only) |
| `v_opportunities_public` view | Published opportunities with joined category/organization names, `is_expired`, and `days_left` |
| `v_application_stats` view | Per-user counts by status for the dashboard |
| Reporting queries (Phase 7) | CTEs, window functions (e.g. `RANK()` of categories by applications, running totals by month), `GROUP BY ... HAVING` |

## 4.6 Vector and hybrid retrieval design

- **Extension:** `CREATE EXTENSION vector;` (pgvector). Planned Docker image: `pgvector/pgvector:0.8.7-pg17` (pgvector 0.8.7 on PostgreSQL 17, checked on the pgvector GitHub page on 2026-12-16).
- **Distance:** cosine distance operator `<=>` (smaller = more similar); similarity = `1 - distance`.
- **Hybrid recommendation query (concept):**
  1. **Hard filter in SQL:** `status = 'published'`, not expired, and no failed mandatory rule for this student.
  2. **Keyword score:** `ts_rank(search_vector, query)`.
  3. **Semantic score:** `1 - (embedding <=> student_interest_embedding)`.
  4. **Preference/urgency scores:** preferred country/category, funding preference, days until deadline.
  5. **Weighted total** with configurable weights, stored in `score_breakdown`.
  A high semantic score **can never** move an opportunity that failed a mandatory rule into the eligible list.
- **RAG retrieval:** top-k chunks from **approved and ready** documents only, filtered by `opportunity_id` where relevant, combining `content_tsv` keyword matches and `embedding` similarity.
- **Filtered vector search caveat:** with an HNSW index plus a `WHERE` filter, PostgreSQL may return fewer than k rows, because the index finds nearest neighbours first and the filter removes some. pgvector 0.8+ offers **iterative index scans** (`SET hnsw.iterative_scan = relaxed_order`) to keep scanning until enough rows pass the filter. We will test this in Phase 8.
- **Stale vectors:** when an opportunity's text changes or it is archived, its embedding is regenerated or it is excluded by the `status`/expiry filter, which runs on the same row, so archived listings never appear.

## 4.7 Backup and recovery plan (implemented in Phase 7/12)

- Data lives in a Docker **named volume**, so `docker compose down` keeps the data; only `docker compose down -v` deletes it.
- Backup: `pg_dump -Fc` (custom format) into `database/backups/` (gitignored).
- Restore: `pg_restore --clean --if-exists` into a fresh database, then verify row counts and run the test suite against it.
