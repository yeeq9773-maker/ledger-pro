# Ledger Pro Frontend Design

**Date:** 2026-05-19
**Stack:** Next.js 14 (App Router), shadcn/ui, Tailwind CSS, TypeScript
**Theme:** Dark
**Backend:** FastAPI at `http://localhost:8000/api/v1`

---

## Architecture

### Pattern
App Router with server components for initial data fetching and client components for interactive mutations. Next.js route handlers proxy all requests to the FastAPI backend, keeping JWT tokens in httpOnly cookies (never accessible to client-side JavaScript).

### Auth Flow
1. User submits login form → POST to `/api/auth/login` (Next.js route handler)
2. Route handler forwards credentials to FastAPI `POST /api/v1/auth/login`
3. On success: route handler sets `access_token` in httpOnly cookie, stores `role` and `email` in a separate readable cookie
4. `middleware.ts` protects all `(app)/*` routes — redirects unauthenticated users to `/login`
5. On 401 from FastAPI: route handler clears cookies, returns 401 → middleware redirects to `/login`

---

## File Structure

```
ledger-pro/
└── frontend/
    ├── app/
    │   ├── (auth)/
    │   │   └── login/
    │   │       └── page.tsx
    │   ├── (app)/
    │   │   ├── layout.tsx            ← sidebar + topbar shell
    │   │   ├── page.tsx              ← dashboard
    │   │   ├── accounts/
    │   │   │   └── page.tsx
    │   │   ├── journal-entries/
    │   │   │   └── page.tsx
    │   │   ├── reports/
    │   │   │   ├── income-statement/page.tsx
    │   │   │   ├── balance-sheet/page.tsx
    │   │   │   ├── trial-balance/page.tsx
    │   │   │   └── cash-flow/page.tsx
    │   │   └── users/
    │   │       └── page.tsx
    │   └── api/
    │       ├── auth/
    │       │   ├── login/route.ts
    │       │   └── logout/route.ts
    │       ├── accounts/
    │       │   └── [[...slug]]/route.ts
    │       ├── journal-entries/
    │       │   └── [[...slug]]/route.ts
    │       ├── reports/
    │       │   └── [[...slug]]/route.ts
    │       └── users/
    │           └── [[...slug]]/route.ts
    ├── components/
    │   ├── ui/                       ← shadcn generated components
    │   ├── layout/
    │   │   ├── Sidebar.tsx
    │   │   └── Topbar.tsx
    │   └── shared/
    │       ├── DataTable.tsx         ← reusable sortable table
    │       ├── ReportFilters.tsx     ← date range / date picker
    │       ├── ExportButtons.tsx     ← PDF + Excel download
    │       └── ConfirmDialog.tsx     ← delete confirmation
    ├── lib/
    │   ├── api.ts                    ← typed fetch helpers (server + client)
    │   └── auth.ts                   ← cookie read helpers
    ├── middleware.ts                 ← auth guard
    ├── next.config.ts
    ├── tailwind.config.ts
    └── package.json
```

---

## Pages

### Login (`/login`)
- Email + password form
- Submit → POST `/api/auth/login`
- On success: redirect to `/` (dashboard)
- On failure: inline error "Invalid email or password"

### Dashboard (`/`)
- 4 KPI cards: Total Assets, Total Liabilities, Equity, Net Income (current month)
- Recent Journal Entries table (last 10): date, description, reference
- Data fetched server-side on page load

### Accounts (`/accounts`)
- Sortable table: code, name, type (badge), cash flow category, status (active/inactive)
- Type badges color-coded: Asset=blue, Liability=red, Equity=purple, Revenue=green, Expense=orange
- **Admin + Accountant:** Create button opens inline form/dialog; Edit (pencil icon); Delete (trash, with confirm dialog)
- **Viewer:** read-only, no action buttons

### Journal Entries (`/journal-entries`)
- Table: date, description, reference, total debit, total credit
- Expandable row → shows individual lines (account code, name, debit, credit)
- **Admin + Accountant:** "New Entry" button opens a form:
  - Date picker, description, optional reference
  - Dynamic line rows (add/remove): account selector, debit, credit
  - Live balance indicator: shows debit total vs credit total, turns green when balanced
  - Submit disabled until balanced and ≥ 2 lines
- **Admin:** Delete entry (with confirm)

### Reports (all 4)

All report pages share the same pattern:
1. Filter bar at top (date range or single date depending on report)
2. "Generate" button fetches data
3. Report rendered as styled table sections
4. Export bar: "Download PDF" and "Download Excel" buttons (admin + accountant only)

| Report | Filter | Sections |
|--------|--------|---------|
| Income Statement | Start + End date | Revenue table, Expenses table, Net Income row |
| Balance Sheet | As-of date | Assets, Liabilities, Equity tables with totals |
| Trial Balance | Start + End date | Account rows with Debit/Credit columns, totals row |
| Cash Flow | Start + End date | Operating, Investing, Financing sections, Net Change |

### Users (`/users`) — admin only
- Table: email, role badge, active status
- Create user: email, password, role selector
- Edit role (dropdown)
- Delete with confirm
- Non-admin users who navigate here see a 403 message

---

## Sidebar Navigation

```
[LedgerPro logo]
─────────────────
Dashboard
Accounts
Journal Entries
Reports
  ├ Income Statement
  ├ Balance Sheet
  ├ Trial Balance
  └ Cash Flow
─────────────────
Users              ← admin only (hidden from other roles)
─────────────────
[avatar] email
Logout
```

Active page highlighted. Reports section collapsible.

---

## Data Flow

### Server Components (initial load)
- Dashboard, Accounts list, Journal Entries list, Users list fetch data server-side
- Route handler reads `access_token` cookie, forwards `Authorization: Bearer <token>` to FastAPI
- On 401: clears cookie, returns 401 → middleware redirects to `/login`

### Client Components (mutations)
- Create/edit/delete actions use client-side `fetch` to Next.js route handlers
- On success: `router.refresh()` re-fetches server component data
- No external state management library (SWR, React Query, Zustand) — Next.js cache is sufficient

### Export Downloads
- Export buttons POST to `/api/reports/[type]/export?format=pdf|excel`
- Route handler proxies to FastAPI, streams binary response with `Content-Disposition: attachment`
- Browser triggers native file download

---

## Error Handling

| Scenario | Behavior |
|----------|---------|
| Wrong credentials | Inline form error |
| Session expired (401) | Auto-redirect to `/login` |
| Insufficient role (403) | "You don't have permission" replaces action |
| Validation error (422) | Toast with field-level message |
| Network / 500 error | Toast "Could not reach server, try again" |
| Not found (404) | Inline "Not found" message |

Toast notifications via shadcn `<Sonner>` positioned bottom-right.

---

## Role-Based UI Rules

| Feature | Admin | Accountant | Viewer |
|---------|-------|-----------|--------|
| View dashboard, accounts, entries, reports | ✓ | ✓ | ✓ |
| Create accounts | ✓ | ✓ | — |
| Create journal entries | ✓ | ✓ | — |
| Delete accounts/entries | ✓ | — | — |
| Export reports (PDF/Excel) | ✓ | ✓ | — |
| User management page | ✓ | — | — |

Role is read from the readable cookie set at login. Server components also enforce role checks; the UI simply hides buttons the user cannot use.

---

## Tech Dependencies

```json
{
  "next": "^14",
  "react": "^18",
  "typescript": "^5",
  "tailwindcss": "^3",
  "shadcn/ui": "latest",
  "@radix-ui/react-*": "via shadcn",
  "lucide-react": "icons",
  "sonner": "toasts",
  "date-fns": "date formatting"
}
```

No charting library (dashboard uses KPI cards, not charts — YAGNI).
No state management library (Next.js cache + router.refresh() is sufficient).

---

## Out of Scope

- Charts / graphs
- Dark/light mode toggle (dark only)
- Mobile responsive layout (desktop-first)
- Real-time updates / websockets
- Pagination (use backend limit params, load more if needed later)
