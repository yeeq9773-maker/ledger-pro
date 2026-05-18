# Ledger Pro Backend — Design Spec
Date: 2026-05-18

## Summary

A multi-user double-entry bookkeeping REST API built with FastAPI, SQLAlchemy 2.0 (sync), PostgreSQL, and Alembic. Three user roles (Admin, Accountant, Viewer) control write access. Four financial reports are computed on-the-fly from journal entry data and exportable as PDF or Excel.

---

## 1. Data Model

### Tables

**users**
- `id` UUID PK
- `email` VARCHAR UNIQUE NOT NULL
- `hashed_password` VARCHAR NOT NULL
- `role` ENUM('admin', 'accountant', 'viewer') NOT NULL
- `is_active` BOOLEAN DEFAULT TRUE
- `created_at` TIMESTAMP

**refresh_tokens**
- `id` UUID PK
- `user_id` UUID FK→users
- `token_hash` VARCHAR NOT NULL
- `expires_at` TIMESTAMP NOT NULL
- `revoked` BOOLEAN DEFAULT FALSE

**accounts** (Chart of Accounts)
- `id` UUID PK
- `code` VARCHAR UNIQUE NOT NULL (e.g. "1000")
- `name` VARCHAR NOT NULL
- `type` ENUM('ASSET', 'LIABILITY', 'EQUITY', 'REVENUE', 'EXPENSE') NOT NULL
- `cash_flow_category` ENUM('OPERATING', 'INVESTING', 'FINANCING') NULLABLE
- `description` TEXT NULLABLE
- `is_active` BOOLEAN DEFAULT TRUE
- `created_at` TIMESTAMP

**journal_entries**
- `id` UUID PK
- `date` DATE NOT NULL
- `description` VARCHAR NOT NULL
- `reference` VARCHAR NULLABLE
- `created_by` UUID FK→users
- `created_at` TIMESTAMP

**journal_entry_lines**
- `id` UUID PK
- `journal_entry_id` UUID FK→journal_entries CASCADE DELETE
- `account_id` UUID FK→accounts
- `debit` NUMERIC(15,2) DEFAULT 0
- `credit` NUMERIC(15,2) DEFAULT 0

### Core Invariant
Every journal entry must have ≥2 lines where `sum(debit) == sum(credit)`. Enforced in the service layer; violations return HTTP 422.

### Reports (no DB tables)
All four reports are computed from `journal_entry_lines` JOINed with `accounts`:
- **Balance Sheet** — point-in-time snapshot: Assets = Liabilities + Equity
- **Income Statement (P&L)** — Revenue minus Expenses over a date range
- **Trial Balance** — all accounts with debit/credit totals over a date range
- **Cash Flow Statement** — activities grouped by `cash_flow_category` over a date range

---

## 2. API Endpoints & Role Permissions

Base path: `/api/v1`

### Auth (`/auth`)
| Method | Path | Roles |
|--------|------|-------|
| POST | `/auth/login` | public |
| POST | `/auth/refresh` | public (valid refresh token) |
| POST | `/auth/logout` | authenticated |

First registered user automatically becomes Admin. All subsequent users are created by Admin via `POST /users`.

### Users (`/users`)
| Method | Path | Roles |
|--------|------|-------|
| GET | `/users` | admin |
| POST | `/users` | admin |
| GET | `/users/{id}` | admin or self |
| PUT | `/users/{id}` | admin |
| DELETE | `/users/{id}` | admin |

### Accounts (`/accounts`)
| Method | Path | Roles |
|--------|------|-------|
| GET | `/accounts` | all |
| POST | `/accounts` | admin, accountant |
| GET | `/accounts/{id}` | all |
| PUT | `/accounts/{id}` | admin, accountant |
| DELETE | `/accounts/{id}` | admin |

### Journal Entries (`/journal-entries`)
| Method | Path | Roles |
|--------|------|-------|
| GET | `/journal-entries` | all (paginated) |
| POST | `/journal-entries` | admin, accountant |
| GET | `/journal-entries/{id}` | all |
| PUT | `/journal-entries/{id}` | admin, accountant |
| DELETE | `/journal-entries/{id}` | admin |

### Reports (`/reports`)
| Method | Path | Roles | Query params |
|--------|------|-------|--------------|
| GET | `/reports/balance-sheet` | all | `date` (YYYY-MM-DD) |
| GET | `/reports/income-statement` | all | `start`, `end` |
| GET | `/reports/trial-balance` | all | `start`, `end` |
| GET | `/reports/cash-flow` | all | `start`, `end` |
| GET | `/reports/balance-sheet/export` | admin, accountant | `date`, `format` (pdf\|excel) |
| GET | `/reports/income-statement/export` | admin, accountant | `start`, `end`, `format` |
| GET | `/reports/trial-balance/export` | admin, accountant | `start`, `end`, `format` |
| GET | `/reports/cash-flow/export` | admin, accountant | `start`, `end`, `format` |

### Dashboard (`/dashboard`)
| Method | Path | Roles |
|--------|------|-------|
| GET | `/dashboard` | all |

Returns: total assets, total liabilities, equity, net income (current month), 10 most recent journal entries.

---

## 3. File Structure

```
backend/
  app/
    core/
      config.py           # pydantic-settings BaseSettings (DB URL, JWT params)
      database.py         # SQLAlchemy engine, SessionLocal, get_db dependency
      security.py         # hash_password, verify_password, create/decode JWT
      deps.py             # get_current_user, require_role([...])
    models/
      user.py             # User, RefreshToken
      account.py          # Account
      journal_entry.py    # JournalEntry, JournalEntryLine
    schemas/
      user.py             # UserCreate, UserOut, UserUpdate
      account.py          # AccountCreate, AccountOut, AccountUpdate
      journal_entry.py    # JournalEntryCreate (with lines list), JournalEntryOut
      report.py           # BalanceSheet, IncomeStatement, TrialBalance, CashFlow
      token.py            # TokenPair, RefreshRequest
    services/
      user_service.py
      account_service.py
      journal_service.py      # enforces debit==credit invariant
      report_service.py       # all 4 report computations via SQL aggregation
      export_service.py       # PDF (reportlab) + Excel (openpyxl) generation
    api/
      v1/
        auth.py
        users.py
        accounts.py
        journal_entries.py
        reports.py
        dashboard.py
        router.py             # mounts all sub-routers
    main.py                   # FastAPI app, mounts /api/v1, CORS, exception handlers
  alembic/
    env.py
    versions/
      001_initial.py
  tests/
    conftest.py               # test DB (SQLite), fixtures: admin_client, accountant_client, viewer_client
    test_auth.py
    test_accounts.py
    test_journal_entries.py
    test_reports.py
```

---

## 4. Auth Design

- **Access token**: JWT (HS256), 15-minute expiry, contains `user_id` and `role`
- **Refresh token**: opaque random token, SHA-256 hashed before storage in DB, 7-day expiry
- **Login**: returns `{ access_token, refresh_token, token_type: "bearer" }`
- **Refresh**: client sends refresh token → server validates hash + expiry + not revoked → issues new access token (refresh token stays valid until expiry)
- **Logout**: marks refresh token as revoked in DB
- **Role guard**: `require_role(["admin"])` dependency raises HTTP 403 if role not in list

---

## 5. Error Handling

| Scenario | HTTP code | Notes |
|----------|-----------|-------|
| Resource not found | 404 | e.g. account ID doesn't exist |
| Duplicate (email, account code) | 409 | |
| Imbalanced journal entry | 422 | includes debit/credit totals in message |
| Validation failure | 422 | Pydantic schema errors |
| Role insufficient | 403 | |
| Unauthenticated | 401 | |
| Unhandled server error | 500 | safe message, no stack trace |

Service layer raises typed Python exceptions; routers map them to HTTP responses. Global handler in `main.py` catches anything else.

---

## 6. Testing Strategy

- Tests use SQLite in-memory DB via overridden `get_db` dependency (no Docker needed)
- `conftest.py` fixtures: `admin_client`, `accountant_client`, `viewer_client` — httpx `TestClient` instances with auth headers pre-set
- Each test module covers: happy path, role rejection (403), validation errors (422)
- `test_journal_entries.py` includes: debit≠credit invariant test, missing lines test
- `test_reports.py` seeds fixed journal entries in fixtures so report numbers are deterministic
- Run with: `pytest --cov=app tests/`

---

## 7. Implementation Order

1. `core/` — config, database, security, deps
2. `models/` + Alembic migration `001_initial.py`
3. `schemas/`
4. Auth service + `/auth` router (login, refresh, logout)
5. User service + `/users` router
6. Account service + `/accounts` router
7. Journal entry service + `/journal-entries` router (with invariant enforcement)
8. Report service + `/reports` router (JSON endpoints)
9. Export service + `/reports/*/export` endpoints
10. Dashboard endpoint
11. Tests for each module
