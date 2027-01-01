# Backend Developer Guide

Welcome to the backend engineering team! This guide explains our architecture, direct SQL conventions, and development workflow.

## Campaign CRUD API

Admins and campaign managers can manage campaigns with a bearer token. The campaign summary contains `id`, `name`, `purpose`, `status`, and `daily_limit`.

| Method | Endpoint | Successful response |
| --- | --- | --- |
| POST | `/api/v1/campaigns` | `201` and the new campaign summary |
| GET | `/api/v1/campaigns` | `200` and an array of summaries |
| GET | `/api/v1/campaigns/{id}` | `200` and one summary |
| PATCH | `/api/v1/campaigns/{id}` | `200` and the updated summary |
| DELETE | `/api/v1/campaigns/{id}` | `204` with an empty body |

To create a campaign, send a nonblank name (up to 255 characters) and purpose. For example:

```json
{"name": "Campus outreach", "purpose": "Invite employers to the placement drive"}
```

The example creates a campaign with status `draft` and a daily limit of `50`. The API records the signed-in user as `created_by`. Allowed statuses are `draft`, `active`, `paused`, and `completed`. A supplied `daily_limit` must be a positive PostgreSQL integer (at most 2,147,483,647).

PATCH accepts one or more editable fields. For example, `{"status": "paused"}` preserves the campaign's name, purpose, and daily limit. Invalid input or a malformed UUID returns `422`. A valid UUID with no matching campaign returns `404` on GET, PATCH, or DELETE. Deleting a campaign referenced by protected outreach history returns `409`.

---

## 1. Tech Stack & Engineering Principles

- **Framework**: FastAPI (asynchronous, type-safe, auto-documenting)
- **Database Driver**: `psycopg` (v3) + `psycopg_pool` (ConnectionPool)
- **Database**: Remote Neon PostgreSQL (Free Tier)
- **Strict Rule: NO ORM**
  - We do NOT use SQLAlchemy ORM, Tortoise, or Peewee.
  - Every query is written as parameterised SQL (`%s` placeholders).
  - Why? Full control over indexes, query plans, execution time, zero magic caching bugs, and rock-solid performance on free-tier compute.
- **Security First**: All endpoints authenticate via JWT. Passwords use bcrypt/argon2. Never commit secrets.

---

## 2. Directory Structure

```
backend/
â”œâ”€â”€ Dockerfile
â”œâ”€â”€ requirements.txt         # (LEAD-ONLY) Root dependencies
â”œâ”€â”€ app/
â”‚   â”œâ”€â”€ main.py              # FastAPI application entry point & router mounting
â”‚   â”œâ”€â”€ core/
â”‚   â”‚   â”œâ”€â”€ config.py        # Settings loaded from environment variables
â”‚   â”‚   â”œâ”€â”€ db.py            # psycopg_pool connection pool & transaction helper
â”‚   â”‚   â”œâ”€â”€ security.py      # JWT creation, password hashing, role guard dependencies
â”‚   â”‚   â”œâ”€â”€ logging.py       # JSON logging & X-Correlation-ID middleware
â”‚   â”‚   â”œâ”€â”€ errors.py        # Centralized HTTP exception classes
â”‚   â”‚   â””â”€â”€ retry.py         # Exponential backoff with jitter helper
â”‚   â”œâ”€â”€ api/v1/              # Endpoint route controllers
â”‚   â”‚   â”œâ”€â”€ auth.py
â”‚   â”‚   â”œâ”€â”€ leads.py
â”‚   â”‚   â”œâ”€â”€ enrichment.py
â”‚   â”‚   â”œâ”€â”€ verification.py
â”‚   â”‚   â”œâ”€â”€ campaigns.py
â”‚   â”‚   â”œâ”€â”€ approvals.py
â”‚   â”‚   â”œâ”€â”€ suppression.py
â”‚   â”‚   â”œâ”€â”€ webhooks.py
â”‚   â”‚   â””â”€â”€ health.py
â”‚   â”œâ”€â”€ services/            # Business logic (dedup, scoring, audit, dispatch)
â”‚   â”œâ”€â”€ repositories/        # Raw SQL queries (leads_repo, contacts_repo, etc.)
â”‚   â”œâ”€â”€ schemas/             # Pydantic request/response models
â”‚   â””â”€â”€ integrations/        # External clients (ContactOut, Snov, Verifier, Email)
â””â”€â”€ tests/
    â”œâ”€â”€ conftest.py
    â””â”€â”€ test_health.py
```

---

## 3. Database & Migrations

All database schema changes are managed via raw SQL migration files in `database/migrations/`:
- `001_users_roles.sql`
- `002_organizations_sources.sql`
- `003_opportunities_contacts.sql`
- `004_enrichment_verification_scores.sql`
- `005_campaigns_drafts_approvals.sql`
- `006_messages_events_suppression.sql`
- `007_jobs_errors_audit.sql`

### Running Migrations:
```bash
# Check what migrations are pending (dry run)
python database/run_migrations.py --dry-run

# Apply all migrations
python database/run_migrations.py
```

The migration runner records checksums in `schema_migrations`. If an already-applied file has been modified, it aborts to prevent drift.

---

## 4. Query Guidelines: Parameterised SQL Only

Always use tuple parameterisation. **NEVER use Python f-strings or `.format()` to construct SQL queries!**

```python
# CORRECT:
with get_conn() as conn:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, title FROM opportunities WHERE status = %s AND score >= %s",
            (status, min_score)
        )
        rows = cur.fetchall()

# FORBIDDEN (SECURITY RISK & CODE REVIEW REJECTION):
cur.execute(f"SELECT * FROM opportunities WHERE status = '{status}'")  # REJECTED!
```

---

## 5. Local Setup & Testing

```bash
# 1. Create Python virtual environment
python -m venv venv
venv\Scripts\activate       # On Windows
# source venv/bin/activate  # On macOS/Linux

# 2. Install dependencies
pip install -r backend/requirements.txt

# 3. Start development server
uvicorn backend.app.main:app --reload --port 8000
```

Visit the interactive OpenAPI docs at `http://localhost:8000/docs`.

### Running Tests:
```bash
pytest backend/tests
```

## Audit Logging Service

- **File:** `backend/app/services/audit_service.py`
- **Helper:** `log_action(conn, actor, action, entity_type, entity_id, details_dict)`
- Writes audit events using parameterized SQL and stores details as JSONB.
- Redacts sensitive information, including email addresses, phone numbers, and authentication tokens, before persistence.
- Uses the caller's database transaction; the service does not commit or roll back independently.
- **Tests:** Run `python -m pytest backend/tests -v`.

## Lead List API: Pagination, Filtering & Sorting (BE-30)

**Endpoint:** `GET /api/v1/leads`

The endpoint returns a paginated response containing `items`, `total`, `page`, `page_size`, and `total_pages`.

### Pagination
- `page`: 1-based page number; defaults to `1`; minimum value is `1`.
- `page_size`: defaults to `25`; allowed range is `1`–`100`.
- Offset is calculated as `(page - 1) * page_size`.
- `total` represents the number of records matching the filters.

### Filters
The endpoint supports these optional query parameters:
- `source`
- `experience_min` and `experience_max` (non-negative values; minimum must not exceed maximum)
- `score_band`: `high`, `medium`, `low`, or `suppressed`
- `status`: `new`, `needs_enrichment`, `verified`, `draft_ready`, `approved`, `sent`, or `closed`
- `assigned_to`
- `search`: searches lead titles and organization names.

### Sorting
- `sort_by` defaults to `discovered_at`.
- Supported fields: `discovered_at`, `score`, `experience_min`, `experience_max`, `organization_name`, and `title`.
- `sort_order` defaults to `desc`; supported values are `asc` and `desc`.
- Sorting uses predefined SQL column and direction allowlists. `o.id ASC` is used as a stable tie-breaker.

### SQL Safety
- User-provided filter values are passed through parameterized SQL queries.
- Sort column names and directions are selected only from predefined allowlists.
- Never interpolate raw user input into SQL statements.

## WorkIndia Scraper (BE-64)

`automation/scrapers/sources/workindia.py` reads schema.org `JobPosting` JSON-LD from the fresher listing page, checks `robots.txt` first, and stops on 403, 429 or CAPTCHA.

## GitHub Hiring Scraper (BE-90)

`automation/scrapers/sources/github_hiring.py` extracts job listings
from public GitHub hiring repositories.

### Repository Configuration

The scraper is registered as `github_hiring` in the approved-source
registry and is disabled by default in the database seed configuration.

The default repository URL is:

https://github.com/SimplifyJobs/New-Grad-Positions

The repository URL is configured through the `base_url` field in
the `sources` table.

Only public HTTPS GitHub repository URLs in the following format
are supported:

https://github.com/owner/repository

The scraper retrieves the raw README.md from the configured
repository and extracts supported HTML job tables.

The seed configuration corrects legacy GitHub homepage URLs
while preserving custom repository URLs and existing enabled status.

### Scraper Features

- Extracts company name, job title, description, experience,
  location, and application URL when available.
- Handles repeated company names represented by arrow symbols.
- Skips job listings marked as closed.
- Rejects invalid GitHub repository URLs.
- Handles rate limits, access-denied responses, network timeouts,
  and unsupported HTML.
- Supports experience formats such as `1+ years`,
  `2 years of experience`, and `0-2 years`.
- Returns unknown experience values for empty or unsupported formats.

### Verification

- GitHub hiring scraper: 42 tests passed.
- Automation test suite: 204 passed, 44 skipped.
- No test failures.
- Initial live repository extraction: 632 job listings.
- Latest live repository extraction: 628 job listings
  (2027-01-01).
- Invalid company symbols: 0 detected in the initial verification.
- PostgreSQL integration tests remain unverified because the
  local database environment is unavailable.
- Four additional regression tests verify missing-field
  preservation, prevention of fabricated experience values,
  and absence of external HTTP requests during parsing.
- Live extraction evidence is available in
  [BE-90 Live Extraction Evidence](evidence/be90_live_extraction.json).

### Source Data Limitations

The configured SimplifyJobs README provides Company, Role,
Location, Application, and Age columns. It does not provide
dedicated job description or experience columns.

When these fields are unavailable, the scraper preserves:

- `description`: empty string (`""`).
- `experience_min`: `None` (JSON `null`).
- `experience_max`: `None` (JSON `null`).

Missing experience values must not be interpreted as zero years.
The scraper does not infer experience from job titles or invent
job descriptions.

### Linked Job Description Investigation

A manual feasibility investigation was performed on the Achievers
Junior Software Engineer listing hosted by Lever.

Job details URL:

https://jobs.lever.co/achievers/fce30ae7-2bfc-4853-862b-fe6ab337feed

The investigation confirmed:

- HTTP response status: 200.
- One schema.org JobPosting JSON-LD block was available.
- Extracted plain-text description length: 7,066 characters.
- The qualifications section explicitly states 0-3 years of
  professional software development experience.
- The introductory section also mentions under 3 years of
  experience, which demonstrates the need for careful interpretation.

This confirms that enrichment is technically feasible for this
specific listing. Reliable extraction across all external job
providers has not been established.

### External Source Compliance

The project requires approved sources only and compliance with
robots.txt and applicable terms of service.

Lever robots.txt was inspected and allows general crawling with
a crawl delay of one second, subject to its content-use signals.
This alone does not establish permission to collect and store
full job descriptions.

Lever is not separately registered in the current approved-source
registry or database seed configuration.

Automatic external job-page enrichment is therefore not implemented
as part of BE-90. It requires explicit source approval, verification
of provider terms, and provider-specific extraction tests.

Until approved enrichment is available, missing fields remain
unchanged and are not populated with fabricated information.

### Live Extraction Evidence

Verification timestamp: 2027-01-01T10:20:56.405432+00:00

Repository:

https://github.com/SimplifyJobs/New-Grad-Positions

| Metric | Result |
| --- | ---: |
| Original live extraction | 632 |
| Subsequent live extraction | 627 |
| Latest live extraction | 628 |
| Missing descriptions | 628 |
| Missing minimum experience | 628 |
| Missing maximum experience | 628 |

Listing counts are point-in-time observations because the
repository is regularly updated.

#### Sample Extracted Records

| Company | Job title | Location | Description | Min experience | Max experience |
| --- | --- | --- | --- | --- | --- |
| Phenom People | Product Development Engineer 1 - AI-Native | Horsham, PA | Empty | null | null |
| Achievers | Junior Software Engineer | Toronto, ON, Canada | Empty | null | null |
| Loop | AI Software Engineer New Grad | SF | Empty | null | null |
| Loop | AI Software Engineer New Grad | Chicago, IL | Empty | null | null |
| Loop | AI Software Engineer New Grad | NYC | Empty | null | null |

All five sample records contain application URLs and the source
name `github_hiring`.

The missing description and experience values reflect actual
source limitations rather than fabricated or assumed data.

### Future Enrichment

Once external providers are explicitly approved, a separate
enrichment component may retrieve job details using structured
JobPosting JSON-LD where available.

The enrichment component should respect provider permissions,
rate limits, URL validation, and access restrictions. When
reliable information cannot be obtained, existing missing
values must be preserved.

### Alternative GitHub Repository Investigation

The public repository `ambicuity/New-Grad-Jobs` was investigated
on 2027-01-01 as an alternative to SimplifyJobs.

Repository:
https://github.com/ambicuity/New-Grad-Jobs

Findings:

- The raw README returned HTTP status 200.
- The README contained Markdown tables but no HTML tables.
- The current GitHub hiring scraper could not extract supported
  job tables from this repository.
- The repository documents an external JSON dataset at
  https://jobs.riteshrana.engineer/jobs.json.
- The documented JSON schema includes a description field,
  but descriptions are unavailable for some providers.
- The documented schema does not include dedicated minimum
  or maximum experience fields.
- Compensation minimum and maximum fields represent salary,
  not experience requirements.
- The repository's MIT licence does not cover third-party
  job postings or employer descriptions.

The live JSON dataset's field coverage was not independently
verified. No alternative source satisfying all BE-90 fields
has been established through this investigation.

### Recommended Source-Specific Optional Fields

Retain SimplifyJobs as the configured GitHub hiring repository.
Subject to reviewer approval, treat description, experience_min,
and experience_max as optional for this source.

When unavailable:

- description remains an empty string.
- experience_min remains None (JSON null).
- experience_max remains None (JSON null).

Downstream components must distinguish unknown experience
from explicitly stated zero years of experience.
Missing experience must not be converted to zero or used
as evidence that a job accepts freshers.

No job descriptions or experience requirements should be
invented or inferred solely from job titles.

Automatic enrichment or alternative source integration
requires separate approval, permission verification,
implementation, and testing.

The final acceptance of these fields as optional remains
subject to reviewer approval.
