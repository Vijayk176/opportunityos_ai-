# 02. Requirements

Status key: ✅ implemented and covered by automated tests · 🟡 implemented and checked by hand ·
⛔ not implemented (reason given).

## 1. Functional requirements

### A. Authentication and roles
| ID | Requirement | Status |
|---|---|---|
| FR-A1 | A visitor can register a **student** account with name, email and password (≥ 8 characters) | ✅ |
| FR-A2 | Users log in and out. The session is an httpOnly cookie | ✅ |
| FR-A3 | Admin accounts cannot be self-registered | ✅ |
| FR-A4 | Every admin endpoint refuses students (403) and anonymous users (401) | ✅ |
| FR-A5 | After 5 failed logins within 15 minutes, further attempts are refused (429) | ✅ |

### B. Discovery
| ID | Requirement | Status |
|---|---|---|
| FR-B1 | Search published listings by keyword (full-text, ranked) | ✅ |
| FR-B2 | Filter by category, country, funding, degree level, field, remote, and include/exclude closed listings. Filters combine with AND | ✅ |
| FR-B3 | Sort by relevance, deadline or newest. Paginate | ✅ |
| FR-B4 | A listing page shows deadline (with time zone), funding, rules, verification status and source | ✅ |
| FR-B5 | Logged-in students can save and unsave listings | ✅ |

### C–D. Profile and eligibility
| ID | Requirement | Status |
|---|---|---|
| FR-C1 | A student edits degree level, field, institution, CGPA (scale 4, 5 or 10), graduation year, nationality, residence, interests, and preferred countries, categories and funding | ✅ |
| FR-D1 | Each eligibility rule is evaluated as **satisfied / failed / unknown**, with an explanation | ✅ |
| FR-D2 | Overall result: eligible / possibly eligible (unknowns) / not eligible. CGPA is converted between scales | ✅ |

### E. Recommendations
| ID | Requirement | Status |
|---|---|---|
| FR-E1 | Personal recommendations with a score and human-readable reasons | ✅ |
| FR-E2 | Not-eligible listings are hidden; possibly-eligible listings are down-weighted (× 0.85) | ✅ |
| FR-E3 | "Similar opportunities" on each listing | ✅ |

### F. Document assistant (RAG)
| ID | Requirement | Status |
|---|---|---|
| FR-F1 | Admins upload PDFs (≤ 10 MB). Text is extracted, chunked and embedded in one transaction | ✅ |
| FR-F2 | Logged-in students ask questions. Answers quote approved documents with page citations | ✅ |
| FR-F3 | If the documents do not contain the answer, the assistant says so instead of guessing | ✅ |
| FR-F4 | An optional local LLM (Ollama) may rephrase answers, but only if it cites valid sources | 🟡 (optional, off by default) |

### G. Applications
| ID | Requirement | Status |
|---|---|---|
| FR-G1 | Track an application through 8 stages, with only valid transitions | ✅ |
| FR-G2 | Checklist tasks and documents, notes, personal target date, history of every change | ✅ |
| FR-G3 | Editing in two tabs never silently overwrites: the stale save gets 409 | ✅ |
| FR-G4 | The dashboard shows counts per stage and upcoming deadlines from real data | ✅ |

### H. Admin and verification
| ID | Requirement | Status |
|---|---|---|
| FR-H1 | Create and edit listings with eligibility rules. The deadline is entered in the provider's time zone | ✅ |
| FR-H2 | Life cycle draft → under review → published → archived. A listing cannot be published after its deadline | ✅ |
| FR-H3 | Marking a listing verified requires an official source. Sample data can never be verified | ✅ |
| FR-H4 | Editing key facts of a verified listing sets it to "needs review" | ✅ |
| FR-H5 | Admin A / Admin B conflict: the second save gets 409 with who saved last and when | ✅ |
| FR-H6 | Review, approve, reject and delete uploaded documents | ✅ |

### I. Notifications
| ID | Requirement | Status |
|---|---|---|
| FR-I1 | A reminder when a watched deadline is within the student's window (default 7 days), and again in the final 24 hours | ✅ |
| FR-I2 | A reminder is **never duplicated**, even with concurrent generators | ✅ |
| FR-I3 | Students are told when a watched listing's deadline changes or the listing is withdrawn | ✅ |
| FR-I4 | Students can mark notifications read and set the reminder window | ✅ |
| FR-I5 | E-mail notifications | ⛔ need an external service (cost) |

### J. Analytics
| ID | Requirement | Status |
|---|---|---|
| FR-J1 | Admin analytics: weekly activity, application funnel, deadlines per week, listings per category, most interest, notification totals | ✅ |
| FR-J2 | No hardcoded statistics: every number is a SQL aggregate | ✅ |

## 2. Non-functional requirements

| ID | Requirement | Evidence |
|---|---|---|
| NFR-1 | **Cost:** zero. No paid API or service for any core feature | Local embeddings, extractive RAG, optional Ollama, Docker, free GitHub Actions |
| NFR-2 | **Integrity:** rules enforced by the database (CHECK, UNIQUE, FK, triggers) | docs/05, tests |
| NFR-3 | **Concurrency:** no lost updates, no duplicate reminders | docs/07 demos 2 and 6, tests |
| NFR-4 | **Security:** OWASP-oriented review; no secrets in Git | docs/12, 22 security tests |
| NFR-5 | **Testability:** automated tests run on every push | 162 backend tests (91 % coverage), CI (docs/14) |
| NFR-6 | **Portability:** runs on Windows with Docker Desktop, or anywhere with Docker | docs/13 |
| NFR-7 | **Honesty:** sample data is labelled. AI output is never presented as verified fact | `is_sample_data`, the verification workflow, the RAG grounding gate |
| NFR-8 | **Usability and accessibility:** responsive layout, keyboard navigation, labels, table views for charts | Frontend |
| NFR-9 | **Performance:** listing search uses indexes (GIN full-text, B-tree, HNSW for vectors) | docs/07 demo 4 |

## 3. Actors and main use cases

```mermaid
flowchart LR
    V((Visitor)) --> S1[Browse and search listings]
    V --> S2[Register]
    St((Student)) --> S1
    St --> S3[Edit profile]
    St --> S4[Check eligibility]
    St --> S5[Get recommendations]
    St --> S6[Ask the document assistant]
    St --> S7[Track applications]
    St --> S8[Read notifications]
    A((Admin)) --> S9[Manage listings and rules]
    A --> S10[Verify with official sources]
    A --> S11[Upload and review PDFs]
    A --> S12[View analytics]
```
