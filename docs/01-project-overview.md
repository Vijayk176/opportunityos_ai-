# 01. Project overview

## 1. Problem

Students in Pakistan who look for scholarships, internships, fellowships, exchanges and competitions face
four problems:
1. Listings are scattered over many websites.
2. Eligibility rules are buried in long PDFs.
3. Deadlines are in different time zones.
4. Applications are tracked in notebooks or spreadsheets.

Many students apply to programmes they do not qualify for, and miss ones they do.

## 2. Solution

**OpportunityOS AI** is a web platform that:

1. collects opportunities in **one searchable catalogue** (keyword, full-text and filters);
2. checks a student's profile against each listing's rules and explains the result **rule by rule**
   (satisfied, failed, or unknown because the profile is missing information);
3. **recommends** listings with an explainable hybrid score: meaning (vector similarity), keywords and
   preferences. Similarity is never treated as eligibility;
4. answers questions about a listing's official PDF documents with **cited page numbers** (RAG), and says
   "not found" instead of guessing;
5. tracks each application through its stages, with a checklist, personal target dates and a history;
6. reminds students of deadlines **exactly once** per reminder, even when several processes run at the same
   time;
7. gives administrators a **verification workflow**:
   - listings need an official source before they can be marked verified;
   - editing key facts sends a listing back to review;
   - two admins editing the same listing cannot overwrite each other.

It is also an **Advanced Database Management Systems** project. The database does real work: constraints,
triggers, views, full-text search, pgvector, transactions, optimistic and pessimistic concurrency control,
isolation levels and indexes. Each of these can be demonstrated live (docs/07).

## 3. Objectives

| # | Objective | Where it is met |
|---|---|---|
| O1 | A normalised (3NF) relational schema with documented, deliberate denormalisation | docs/05 |
| O2 | Integrity enforced by the database itself (constraints, triggers), not only by the application | docs/05, tests |
| O3 | Correct behaviour under concurrency (optimistic locking, `FOR UPDATE`, `ON CONFLICT`) | docs/07, docs/10, docs/11 |
| O4 | Measured index benefits (`EXPLAIN ANALYZE` before and after) | docs/07 |
| O5 | Semantic search and RAG with pgvector, running locally and free | docs/08, docs/09 |
| O6 | A polished, working full-stack application with role-based access | Phases 4–10 |
| O7 | Security, automated tests, Docker and CI | docs/12, docs/13, docs/14 |
| O8 | Zero cost: no paid API or service is needed for any core feature | All |

## 4. Scope

**In scope**
- Student and admin roles.
- 12 clearly labelled **fictional sample listings** with sample PDFs.
- Local AI: an embedding model running on the CPU, plus an optional local LLM through Ollama.
- In-app notifications.
- Docker and CI.

**Out of scope (and why)**

| Not included | Reason |
|---|---|
| Real scholarship data | Real data would need verification; inventing it would be dishonest. The admin workflow is ready for real data |
| E-mail and push notifications | They need an external, usually paid, service |
| Scraping other websites | Legal and ethical concerns, and it breaks easily |
| Payments | Not needed |

## 5. Modules (A–J)

| Module | What it does | Doc |
|---|---|---|
| A. Auth and roles | Register, log in and log out (Argon2id, httpOnly JWT cookie, throttling); student and admin roles | docs/12 |
| B. Discovery | Search, filters, sorting, pagination, listing detail, save | docs/06 |
| C. Profile | Academic profile and preferences | docs/05 |
| D. Explainable eligibility | Each rule is evaluated as satisfied, failed or unknown, with an overall result | docs/05 |
| E. Recommendations | Hybrid score (semantic 50, keyword 20, category 15, country 10, funding 5), with reasons | docs/08 |
| F. RAG assistant | Questions about PDFs, with page citations and a grounding gate | docs/09 |
| G. Application command center | Stages, checklist, notes, history, optimistic locking | docs/05 |
| H. Admin and verification | Listing editor, state machine, sources, verification, documents, Admin A/B conflict | docs/10 |
| I. Notifications | Deadline and target-date reminders without duplicates, notices about listing changes | docs/11 |
| J. Analytics | Student dashboard and admin analytics computed from real rows | docs/11 |

## 6. Technology (all free and open source)

| Layer | Technology |
|---|---|
| Frontend | Next.js 16, React, TypeScript, Tailwind CSS, shadcn/ui, Lucide, Recharts, React Hook Form + Zod |
| Backend | FastAPI, Pydantic, SQLAlchemy 2, Alembic, Pytest |
| Database | PostgreSQL 17 + pgvector 0.8.7 (Docker) |
| AI | fastembed (all-MiniLM-L6-v2, 384 dimensions), PyMuPDF, optional Ollama |
| DevOps | Docker Compose, GitHub Actions |

## 7. Documentation map

| Doc | Content |
|---|---|
| 01 | This overview |
| 02 | Requirements |
| 03 | Architecture |
| 04 | Setup guide |
| 05 | Database design, data dictionary, normalisation |
| 06 | API reference |
| 07 | Database demonstrations |
| 08 | AI recommendations |
| 09 | RAG assistant |
| 10 | Admin and verification |
| 11 | Notifications and analytics |
| 12 | Security and testing |
| 13 | Docker |
| 14 | Continuous integration |
| 15 | Progress record and decisions |

