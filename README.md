# Leave Management — Grubbs Co. take-home assessment

A web application where employees request time off, managers approve or reject requests, and employees can return later to see the saved outcome and its history.

> **Status (2026-12-22):** in progress. **The core end-to-end workflow works and all business rules are enforced.** Done: #1–#9 (#9 delivered on branch `feature/leave-rules` via [pull request #22](https://github.com/yasheers/leave-management/pull/22)). In progress: test gap review (#10) and UX/accessibility polish (#11). Next: QA pass (#12), final README and clean-checkout check (#13). Sections 4–8 are updated at checkpoints during delivery.

**Quick links:** [Task board](https://github.com/users/yasheers/projects/1) · [Issues](https://github.com/yasheers/leave-management/issues) · [Commit history](https://github.com/yasheers/leave-management/commits/main) · Pull request: [#22 — business rules (#9)](https://github.com/yasheers/leave-management/pull/22)

---

## 1. Initial plan (written before coding — 2026-12-20)

> This section is kept as originally written. Changes made during delivery are recorded in the **Decision log** and in **Plan changes** below, not by editing this section.

### 1.1 Problem

Employees request leave through informal messages, so requests get lost and outcomes are unclear. Managers have no single place to review requests or communicate decisions. The product must give both roles one reliable, persistent source of truth.

### 1.2 Users and journeys

**Employee**
1. Signs in with email and password.
2. Sees their dashboard: remaining annual leave balance and a list of their requests with status.
3. Creates a request: leave type, start date, end date, optional reason. Sees the number of working days before submitting.
4. Receives clear feedback: success, or a specific validation error (e.g. overlap, insufficient balance).
5. Can cancel a request while it is still pending.
6. Returns later, opens a request and sees its status, the manager's decision, comment, who decided and when.

**Manager**
1. Signs in with email and password.
2. Sees a review queue of pending requests from their team, oldest first.
3. Opens a request and sees the employee, dates, working days, type, reason and the employee's current balance.
4. Approves (optional comment) or rejects (comment required). Confirms the action.
5. Can view previously decided requests for their team.

**Core end-to-end workflow:** employee submits → manager approves or rejects → employee sees saved outcome.

### 1.3 Open questions and chosen answers

| # | Question | Chosen answer (assumption) |
|---|---|---|
| Q1 | Which leave types? | **Annual** (deducted from balance) and **Unpaid** (no balance). Sick leave left as an idea — it usually needs backdating and evidence rules. |
| Q2 | How is duration counted? | **Working days, Monday–Friday.** Public holidays are not modelled (documented limitation). |
| Q3 | Half days? | No — full days only in this version. |
| Q4 | Can requests be in the past? | No. Start date must be today or later. |
| Q5 | Can a request span two calendar years? | No. Balances are per calendar year, so a request must start and end in the same year. |
| Q6 | What is the annual allowance? | 20 working days per employee per calendar year, stored per user (seeded). |
| Q7 | Do pending requests reserve balance? | Yes. Approved + pending annual days cannot exceed the allowance, so employees cannot over-book while waiting. Re-checked at approval. |
| Q8 | Can an employee edit a request? | No. They cancel a pending request and submit a new one. This keeps history simple and honest. |
| Q9 | Can a decision be changed? | No. Approved/rejected/cancelled are final in this version. |
| Q10 | Can an employee cancel approved leave? | Not in this version (would need manager acknowledgement). Recorded as an idea. |
| Q11 | Who does a manager review? | Only their **direct reports** (each employee has one manager). |
| Q12 | Do managers request leave? | Not in this version — the seeded manager has no manager above them. Documented limitation. |
| Q13 | Must a rejection have a reason? | Yes — a comment is required on rejection so the employee understands the outcome. Optional on approval. |
| Q14 | What if two decisions arrive at once? | The first one wins. The backend locks the row and only acts if the status is still `PENDING`; the second gets a clear conflict error. |
| Q15 | Notifications (email)? | Out of scope. The employee sees the outcome in the app. Recorded as an idea. |

### 1.4 Proposed business rules

**Request validation (on create)**
- R1. `end_date` ≥ `start_date`.
- R2. `start_date` ≥ today.
- R3. Start and end in the same calendar year.
- R4. Request must contain at least one working day (a weekend-only request is rejected).
- R5. Must not overlap any of the employee's own `PENDING` or `APPROVED` requests.
- R6. For Annual leave: approved + pending + requested days ≤ allowance for that year.
- R7. Reason optional, max 500 characters.

**State changes**
- R8. Statuses: `PENDING` → `APPROVED` | `REJECTED` | `CANCELLED`. No other transitions.
- R9. Only the owning employee can cancel, and only while `PENDING`.
- R10. Only the employee's manager can approve or reject, and only while `PENDING`.
- R11. Rejection requires a comment (1–500 characters). Approval comment optional.
- R12. Balance (R6) is re-checked at approval time.
- R13. Every state change is recorded (who, when, from → to, comment) and shown to the employee.

**Access control (enforced in the API, not only the UI)**
- A1. Every endpoint except login requires an authenticated session.
- A2. Employees can only list and view their own requests.
- A3. Managers can list and view requests of their direct reports only.
- A4. A user asking for a request they are not allowed to see gets **404**, not 403, so the API does not reveal that it exists.
- A5. Employees cannot call manager actions (approve/reject) — **403**.
- A6. Role and identity come from the server session, never from data sent by the browser.

### 1.5 Technical approach (proposed)

| Layer | Choice | Why |
|---|---|---|
| Frontend | Next.js (React, TypeScript) | Matches company stack; good routing and developer experience. |
| Backend | Django + Django REST Framework | Matches company stack; built-in auth, password hashing, migrations, admin, test runner. |
| Database | PostgreSQL 16 | Required; transactions and row locking for R14/Q14. |
| Auth | Django session authentication with CSRF protection | Server-side sessions in an HttpOnly cookie; no tokens in browser storage. Next.js rewrites `/api/*` to Django so the browser sees one origin and cookies/CSRF work simply. |
| Runtime | Docker Compose: `db`, `backend`, `frontend` | Required; one command to run everything. |

### 1.6 Data model (proposed)

- **User** (Django custom user): email (login), name, role (`EMPLOYEE` / `MANAGER`), manager (FK to User, nullable), annual allowance (default 20).
- **LeaveRequest**: employee (FK), leave type, start date, end date, working days (calculated by server), reason, status, created/updated timestamps.
- **LeaveRequestEvent**: request (FK), actor (FK), from status, to status, comment, timestamp.

### 1.7 Priorities

**Must (minimum outcome)**
- Docker Compose with PostgreSQL, migrations, seed data, example env file.
- Login/logout with seeded users (2 employees, 1 manager).
- Employee: create request, list own requests, see outcome.
- Manager: review queue, approve, reject with comment.
- Backend access rules A1–A6.

**Should**
- Validation rules R1–R7 with clear error messages.
- Balance display and enforcement.
- Cancel pending request.
- Decision history per request.
- Safe handling of simultaneous decisions.
- Backend automated tests for access and rules.
- Empty, loading and error states; confirmation dialogs; keyboard-accessible controls.

**Could / ideas (not planned for this delivery)**
- Sick leave with backdating, half days, public holiday calendar.
- Email notifications.
- Cancel approved leave with manager acknowledgement.
- Team calendar view for managers to spot overlaps.
- Managers requesting their own leave via a higher-level approver.
- Deployment.

### 1.8 Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Two-day timebox | Unfinished or unverified work | Build the thinnest end-to-end flow first; record honest limitations. |
| Cross-origin cookie/CSRF problems | Login fails in Docker | Proxy API through Next.js so everything is same-origin; verify early on Day 1. |
| Access rules only in UI | Users could read/act on others' data via API | Enforce in DRF querysets/permissions; test with direct API calls. |
| Date/working-day bugs | Wrong balances | Server is the single source for day counts; unit-test the calculation. |
| Concurrent decisions | Double processing | Transaction + row lock + status check. |
| Docker works only on my machine | Reviewer cannot run it | Clean-checkout test in a fresh folder before submitting. |

### 1.9 Verification plan

- Manual QA of the full cross-role journey in the browser, recorded in the QA table (Section 6).
- Direct API checks (curl / REST client) for access rules and failure paths — not only screen interactions.
- Database checks (`psql` / Django admin) to confirm stored state after key actions.
- Django automated tests for access rules A1–A6 and rules R1–R13.
- Restart check: `docker compose down` then `up` — data must persist.
- Clean-checkout check: fresh clone → follow README only → working app.

### 1.10 Plan changes

_Changes made after the initial plan was committed. Section 1.1–1.9 above is unchanged._

| Date | Change | Reason |
|---|---|---|
| 2026-12-21 | Seed data has **two managers and three employees** (Maya → Alice, Ben; Omar → Chloe), more than the minimum of two employees and one manager | A second team is needed to prove a manager only sees their own direct reports (A3) |
| 2026-12-21 | Seed data runs **automatically on every backend start** (idempotent; `SEED_DEMO_DATA=0` turns it off) | Reviewers get working demo logins and sample requests with no extra step |
| 2026-12-21 | Repository moved from a OneDrive folder to `C:\dev\leave-management` | OneDrive sync and file locks interfere with Docker and `node_modules` |
| 2026-12-21 | Implementation continued with **Claude Code in VS Code**, issue by issue, using a project context file (`CLAUDE.md`) | Changes made and tested directly in the repo, with each diff reviewed before acceptance |
| 2026-12-21 | #6 shipped create/list/detail/balance with R1, R4 and R7 only; past dates (R2), same-year (R3), overlap (R5), allowance (R6), cancel (R9) and approval re-check (R12) moved together into #9 | Keeps #6 small and gives #9 a meaningful, self-contained change for the branch + pull request |
| 2026-12-21 | Simultaneous-decision protection (Q14) delivered in #7 rather than #9 | The approve/reject service was being written in #7; locking belongs in the same function |
| 2026-12-21 | Balance year: after testing in December, a year switcher (this year / next year) for the employee balance is added to #9 | Seed and real requests made in December are often for January; showing only the current year confused the employee view |
| 2026-12-22 | #8 delivered as an audit (one table-driven access test) rather than new code | #6 and #7 already scoped every query; the audit proved it and found no access bug |
| 2026-12-22 | R1 and R4 moved from the serializer into the service layer with R2–R6 in #9 | All request rules in one place, so scripts and admin actions are checked the same way as the API |

---

## 2. Decision log

| Date | Decision | Rationale | User impact | Verification |
|---|---|---|---|---|
| 2026-12-20 | Next.js + Django REST + PostgreSQL | Company stack; Django gives auth, migrations, tests out of the box | None directly; faster reliable delivery | Docker startup check |
| 2026-12-20 | Session auth via Next.js `/api` proxy | Same-origin cookies, HttpOnly session, CSRF handled by Django | Simple, secure sign-in | Login works in Docker; API rejects unauthenticated calls |
| 2026-12-20 | Working days Mon–Fri, no public holidays | Keeps scope achievable in two days | Day counts may include a holiday | Documented limitation; unit tests on calculation |
| 2026-12-20 | Pending requests reserve balance | Prevents over-booking while waiting for decisions | Employee sees accurate remaining balance | Rule tests R6/R12 |
| 2026-12-20 | Rejection comment required | Employee must understand why | Clear outcome | API test: reject without comment → 400 |
| 2026-12-20 | 404 for other users' requests | Avoids revealing data exists | Privacy between users | API tests A2–A4 |
| 2026-12-21 | Custom user model: sign in with email; `role`, `manager` and `annual_allowance` on the user | Staff identify by work email; role and reporting line drive every access rule | Users sign in with their work email | Migration `core.0001_initial`; seed tests |
| 2026-12-21 | API URLs have no trailing slash (`APPEND_SLASH = False`) | Next.js rewrites strip trailing slashes; avoids redirects through the proxy | None visible | `/api/health` 200 through the proxy |
| 2026-12-21 | Database check constraint: end date ≥ start date | Backstop for R1 even if API validation were bypassed | Invalid dates can never be stored | Migration constraint `leave_end_on_or_after_start` |
| 2026-12-21 | `LeaveRequestEvent` table records every status change (who, when, from → to, comment) | Employees can see the full history of a request (R13); auditability | Transparent outcomes | Seed creates events; detail view (#6) |
| 2026-12-21 | Seed is idempotent: users reset to known values; sample requests added only for users with none | Repeatable sample data that never overwrites testing data | Demo logins always work | `test_seed_is_repeatable` |
| 2026-12-21 | Django sessions (10-hour, HttpOnly, SameSite=Lax cookie) instead of browser-stored tokens; CSRF also enforced on login; one generic error for failed sign-ins | Page scripts cannot read the session cookie, and logout ends the session on the server. DRF skips CSRF for anonymous users, so login needs an explicit check. A generic error does not reveal which emails have accounts | Users stay signed in for a working day; a failed sign-in does not say whether the email or password was wrong | `core/test_auth.py` (7 tests); curl through the proxy: 403 before login, 200 after, 403 after logout |
| 2026-12-21 | Frontend role guard (`AppShell`) handles navigation only; the backend is the security boundary | Browser redirects can be bypassed; the API must enforce access itself | Each role lands on its own home page | Browser: employee opening `/review` is sent to `/requests`; API tests |
| 2026-12-21 | `?next=` after sign-in is followed only for internal paths | Prevents open redirects to other sites | — | Browser: `//evil.example` and `/\evil.example` rejected |
| 2026-12-21 | Working days are previewed in the form but always recalculated and stored by the server; any client value is ignored | The server is the single source of truth for balances | The number the employee sees is the number saved | `test_requests.py`: client value ignored; browser: 5 May–6 Jun 2027 previewed and saved as 23 |
| 2026-12-21 | A request counts towards the allowance of the year it starts in; the employee dashboard shows the current year | Balances are per calendar year (Q5), and R3 will stop requests from spanning two years | In December, leave booked for January does not change the balance shown; a note explains this (year switcher planned in #9) | `BalanceTests`; browser as Alice |
| 2026-12-21 | Every request query is scoped through one helper, `visible_requests()` (the owner, or the owner's manager) | List, detail and actions cannot disagree about who may see what (A2–A4) | Employees and managers only ever see what they are entitled to | `test_review.py`; Omar gets 404 on Alice's request |
| 2026-12-21 | The first decision wins: the row is locked while deciding, and later attempts get 409 with the existing outcome | Two tabs or a double click must not overwrite a final decision (Q9, Q14) | The manager sees "This request has already been approved." and the page reloads the real status | `SimultaneousDecisionTests` (fails if the lock is removed); curl: second approval returns 409 |
| 2026-12-21 | Managers see the employee's balance for the year the leave starts in, not the current year | Balances are per calendar year (Q5), and requests made in December are often for January | The manager decides using the allowance the leave will actually use | `ManagerDetailTests`; browser as Maya |
| 2026-12-22 | Access rules are verified by one table-driven test that every new endpoint must join | Shows every role × endpoint at a glance and fails loudly when a route is added without access rules | None directly; prevents data leaks between users and teams | `core/test_access_matrix.py`; confirmed it fails when access checks are deliberately broken |
| 2026-12-22 | All request rules (R1–R6) are checked in one service function, not in the serializer | One place to read, test and explain; scripts and admin actions get the same checks as the API | Same clear message wherever a request comes from | `core/test_rules.py`; `ServiceLayerTests` calls the service directly |
| 2026-12-22 | Creating a request locks the employee's row | Two submissions at the same moment could otherwise both pass the overlap and allowance checks | Employees can't double-book by submitting twice quickly | Code review; same locking pattern as Q14 |
| 2026-12-22 | R12 returns 409 and leaves the request pending | Like a second decision, it is a change in state, not bad input; the manager can still reject | The manager sees how many days are left and decides again | `ApprovalAllowanceTests`; browser check by lowering the allowance |
| 2026-12-22 | Balance can be viewed for this year and next only (`?year=`, otherwise 400) | R2 and R3 mean leave can only be booked in those two years | Year switcher on My requests; the form shows the balance for the start date's year | `BalanceYearTests`; browser |
| 2026-12-22 | Confirmation dialogs without fields start with focus on the safe button ("Keep request") | A stray Enter must not trigger an action that can't be undone | Safer keyboard use | Browser check of initial focus |
| 2026-12-21 | Approve and reject use an accessible confirmation dialog (focus moves in and is trapped, Esc/Cancel close it, focus returns) | Decisions are final (Q9), so they need a deliberate confirmation that keyboard users can complete | Fewer accidental decisions; usable without a mouse | Browser and manual keyboard checks |

---

## 3. Task tracking and evidence

- **Task board:** [Leave Management delivery](https://github.com/users/yasheers/projects/1) — columns *Ideas / Not implemented*, *Todo*, *In progress*, *Done*. Ideas that were considered but not built are kept in the first column (#14–#21).
- **Issues:** #1–#13 are the ordered delivery tasks (each with outcome, completion check and dependencies); #14–#21 are ideas.
- **Initial plan evidence:** `docs/evidence/2026-12-21-initial-board.png` (board before implementation) and the commit history showing the plan committed before any code.
- **Progress evidence:** further dated board screenshots in `docs/evidence/`.
- **Pull request:** [#22](https://github.com/yasheers/leave-management/pull/22) — issue #9 built on branch `feature/leave-rules`; description lists rules, defects fixed, tests and manual steps, with screenshots; self-reviewed with a line comment, then merged into `main`. `Closes #9` closed the issue and moved it to Done.

---

## 4. Setup guide

> Verified on Windows 11 with Docker Desktop. A full clean-checkout check is done at the end of delivery (#13).

### Prerequisites
- **Docker Desktop** with Docker Compose v2 (tested with Docker 29.10, Compose 5.8). On Windows, WSL 2 must be enabled (`wsl --install` in an administrator PowerShell, then restart).
- **Git**.
- Nothing else is needed locally — Python, Node.js and PostgreSQL run inside containers.

### Run
```bash
git clone https://github.com/yasheers/leave-management.git
cd leave-management
cp .env.example .env          # Windows PowerShell: copy .env.example .env
docker compose up --build
```

On every backend start these run **automatically**: database migrations, then the idempotent demo seed.

| What | URL |
|---|---|
| App | http://localhost:3000 |
| API health check | http://localhost:8000/api/health |

### Demo accounts (synthetic — not real people)
All use the password **`LeaveDemo!2026`**.

| Email | Role | Reports to | Starting data |
|---|---|---|---|
| maya.manager@grubbs.test | Manager | — | Reviews Alice and Ben |
| omar.manager@grubbs.test | Manager | — | Reviews Chloe |
| alice.employee@grubbs.test | Employee | Maya | 1 pending, 1 approved |
| ben.employee@grubbs.test | Employee | Maya | 1 rejected (with comment) |
| chloe.employee@grubbs.test | Employee | Omar | No requests (empty state) |

### Stop, restart and reset
| Action | Command | Data |
|---|---|---|
| Stop | `docker compose down` | **Kept** (PostgreSQL volume) |
| Start again | `docker compose up` | Kept |
| Rebuild after code changes | `docker compose up --build` | Kept |
| **Destructive reset** | `docker compose down -v` then `docker compose up --build` | **Deleted**, then re-seeded |

### Tests
```bash
docker compose exec backend python manage.py test core
```

---

## 5. Product rules as implemented

_Updated as rules ship. Rule IDs refer to section 1.4._

| Rule | Status |
|---|---|
| A1 Every endpoint except health, CSRF and login requires a session | Implemented (#5) |
| A2 Employees list and view only their own requests | Implemented (#6) |
| A3 Managers list and view only their direct reports' requests | Implemented (#7) |
| A4 Requests a user may not see return 404 | Implemented (#6, #7) |
| A5 Employees cannot use manager actions (403) | Implemented (#7) |
| A6 Identity and role come from the server session | Implemented (#5); verified by the access matrix (#8) |
| R1 End date ≥ start date | Implemented — API validation (#6) + database constraint (#3) |
| R2 Start date not in the past | Implemented (#9); date picker also starts at today |
| R3 Start and end in the same calendar year | Implemented (#9) |
| R4 At least one working day | Implemented (#6) |
| R5 No overlap with own pending/approved requests | Implemented (#9); inclusive dates; rejected/cancelled don't block |
| R6 Annual leave within allowance (pending reserves balance) | Implemented (#9); form warns before submitting |
| R7 Reason optional, max 500 characters | Implemented (#6) |
| R8 Only Pending → Approved / Rejected / Cancelled | Implemented (#7, #9); otherwise 409 |
| R9 Employee can cancel own pending request | Implemented (#9); manager 403, others 404 |
| R10 Only the employee's manager decides, only while pending | Implemented (#7); otherwise 409 |
| R11 Rejection requires a comment | Implemented (#7) |
| R12 Balance re-checked at approval | Implemented (#9); 409, request stays pending |
| R13 Every state change recorded | Implemented (#6 create, #7 decisions, #9 cancel) |
| Q14 Simultaneous decisions: first one wins | Implemented (#7) |

### Access matrix

Every cell is checked by `core/test_access_matrix.py` (each call rolled back so cells can't affect each other; every response is also scanned for names or emails the user shouldn't see; the test fails if a route is added without a row).

| Endpoint | Anonymous | Employee (own) | Employee (other's) | Manager (own team) | Manager (other team) |
|---|---|---|---|---|---|
| `GET /api/health` | 200 | 200 | 200 | 200 | 200 |
| `GET /api/auth/csrf` | 200 | 200 | 200 | 200 | 200 |
| `POST /api/auth/login` | 200 / 400 ¹ | 200 / 400 ¹ | 200 / 400 ¹ | 200 / 400 ¹ | 200 / 400 ¹ |
| `POST /api/auth/logout` | 403 | 204 | 204 | 204 | 204 |
| `GET /api/auth/me` | 403 | 200 | 200 | 200 | 200 |
| `GET /api/me/balance?year=` | 403 | 200 (own only) | 200 (own only) | 200 (own only) | 200 (own only) |
| `GET /api/leave-requests` | 403 | 200 (own only) | 200 (own only) | 200 (empty) ² | 200 (empty) ² |
| `POST /api/leave-requests` | 403 | 201 | 201 | 403 | 403 |
| `GET /api/leave-requests/<id>` | 403 | 200 | 404 | 200 | 404 |
| `PATCH/PUT/DELETE /api/leave-requests/<id>` | 403 | 405 | 405 | 405 | 405 |
| `POST /api/leave-requests/<id>/approve` | 403 | 403 | 404 | 200 (409 if decided or over allowance) | 404 |
| `POST /api/leave-requests/<id>/reject` | 403 | 403 | 404 | 200 (400 no comment, 409 if decided) | 404 |
| `POST /api/leave-requests/<id>/cancel` | 403 | 200 (409 if not pending) | 404 | 403 | 404 |
| `GET /api/team/leave-requests?status=pending\|decided` | 403 | 403 | 403 | 200 (direct reports only) | 200 (direct reports only) |

¹ 200 with correct credentials, 400 "Incorrect email or password." otherwise; 403 without a CSRF token.
² Managers do not request leave in this version (Q12).
"Own" / "other's" applies only to endpoints about one request; for the rest both columns are the same.


---

## 6. QA record

_Executed checks so far. The full scenario table is completed in #12._

| ID | Scenario / preconditions | Steps / test data | Expected result | Actual result | Status |
|---|---|---|---|---|---|
| QA-01 | Fresh clone, `.env` from example | `docker compose up --build`, open localhost:3000 | Page shows API ok and database postgresql | "API status: ok · database: postgresql" (2026-12-21) | Pass |
| QA-02 | Fresh database | Watch backend logs on start | Migrations applied, 5 demo users seeded | `core.0001_initial OK`, 5 users listed | Pass |
| QA-03 | Seed already run | Restart backend (seed runs again) | No duplicate users or requests | Same counts (`test_seed_is_repeatable`) | Pass |
| QA-04 | Signed out | `GET /api/auth/me` via localhost:3000 | 403 | 403 | Pass |
| QA-05 | Signed out | Login with wrong password; then with unknown email | 400, same generic message for both | 400 "Incorrect email or password." for both | Pass |
| QA-06 | Signed out | `POST /api/auth/login` without CSRF token | 403 | 403 | Pass |
| QA-07 | Signed out | Login `ALICE.Employee@grubbs.test` / `LeaveDemo!2026` | 200, user returned without password; HttpOnly session cookie | 200; cookie HttpOnly, SameSite=Lax, 10 h | Pass |
| QA-08 | Signed in as Alice | `POST /api/auth/logout`, then `GET /api/auth/me` | 204, then 403 | 204, then 403 | Pass |
| QA-09 | Signed in as Alice | Refresh the page | Still signed in | Still signed in | Pass |
| QA-10 | Signed in as Alice | Open `/review` | Redirected to `/requests` | Redirected | Pass |
| QA-11 | Signed in as Alice | Sign out, sign in as Maya | URL after sign-out is plain `/login`; Maya lands on Team requests | As expected | Pass |
| QA-12 | Signed out | Complete sign-in using Tab and Enter only | Possible, with visible focus outline | As expected | Pass |
| QA-13 | Signed in | `docker compose stop backend`, refresh; then start backend, "Try again" | Error message with Try again; recovers | As expected | Pass |
| QA-14 | Signed out | Sign in on Slow 3G (dev tools) | Button disabled, shows "Signing in…" | As expected | Pass |
| QA-15 | Signed out | `/login?next=//evil.example` then sign in | Stays on this site | Stays on this site | Pass |
| QA-16 | Alice signed in | New request with empty dates; then Sat–Sun only | Field errors from the API | Errors shown next to the fields | Pass |
| QA-17 | Alice signed in | Annual leave 5 May – 6 Jun 2027 | Preview and saved value both 23 working days | 23 previewed, 23 saved | Pass |
| QA-18 | Alice signed in | Submit a valid request | Banner, list row, detail page and database match | All match | Pass |
| QA-19 | Ben signed in | Open his rejected request | Status Rejected with manager's comment and history | As expected | Pass |
| QA-20 | Chloe signed in | Open My requests; open Alice's request URL | Empty state; "We couldn't find this request" (404) | As expected | Pass |
| QA-21 | Alice signed in, API call blocked | Load My requests; then Try again | Error with Try again; recovers | As expected | Pass |
| QA-22 | Alice signed in | Submit a request using only the keyboard, including dates | Possible | As expected | Pass |
| QA-23 | Alice signed in | Reason longer than 500 characters | Counter turns red; field error on submit | As expected | Pass |
| QA-24 | Alice signed in | Submit, then press browser Back | Does not return to the filled form | As expected | Pass |
| QA-25 | Alice signed in | End date before start date | Preview warning; API error on submit | As expected | Pass |
| QA-26 | Alice signed in, 375 px wide | Open My requests | Table scrolls inside its card; page does not overflow | As expected | Pass |
| QA-27 | Maya signed in | Open `/requests/new` | Redirected to Team requests | As expected | Pass |
| QA-28 | Alice has pending requests | Maya opens Team requests → Pending | Alice's requests listed, oldest first; Chloe's not listed | As expected | Pass |
| QA-29 | Maya signed in | Open a pending request | Employee, balance for the leave's year, reason and history shown | As expected | Pass |
| QA-30 | Maya, pending request | Approve with a comment | Banner, status Approved, buttons removed; event recorded | As expected | Pass |
| QA-31 | Maya, pending request | Reject with no comment; then with a reason | Field error; then saved as Rejected with the reason | As expected | Pass |
| QA-32 | Request already approved | `POST …/approve` again (curl) | 409 "This request has already been approved." | 200 then 409 | Pass |
| QA-33 | Same request open in two tabs | Approve in one, reject in the other | Second shows conflict message and reloads real status | As expected | Pass |
| QA-34 | Two decisions at the same moment | Automated test with two DB connections | Only the first is saved | Only first saved; test fails if row lock removed | Pass |
| QA-35 | After Maya's decisions | Alice opens My requests and the detail pages | Both outcomes and comments visible in list and history | As expected | Pass |
| QA-36 | Omar signed in | Open Team requests; open Alice's request URL | Empty queue; 404 "We couldn't find this request" | As expected | Pass |
| QA-37 | Decision dialog open | Press Tab repeatedly; Esc; Cancel | Focus stays inside; Esc/Cancel close and return focus to the button | As expected | Pass |
| QA-38 | Maya signed in | Approve using only the keyboard | Possible; focus lands on the success banner | As expected | Pass |
| QA-39 | Decision dialog open | Rejection reason longer than 500 characters | Counter turns red; field error | As expected | Pass |
| QA-40 | Maya on Decided tab | Open a request, press browser Back | Returns to the Decided tab | As expected | Pass |
| QA-41 | Dialog open with a comment typed | `docker compose stop backend`, confirm; then start backend and retry | Error shown, comment kept; retry succeeds | As expected | Pass |
| QA-42 | Phone width | Dialog and review tables | Usable, no overlap | As expected | Pass |

| QA-43 | All endpoints, six users | Automated access matrix (`test_access_matrix.py`) | Exact status code per cell; no leaked names/emails | All cells pass; test fails when access code is deliberately broken (6 and 12 failures) | Pass |
| QA-44 | Alice signed in | `?employee=<Chloe>` on list and balance; body with `employee`, `status`, `working_days`, `decided_by`, `role` on create | Ignored: own data only; saved as Alice, Pending, server-counted days | As expected | Pass |
| QA-45 | Any signed-in user | `PATCH`/`PUT`/`DELETE` a request | 405 — requests can't be edited | 405 | Pass |
| QA-46 | Alice signed in, then deactivated | Call `/api/auth/me` | 403 immediately | 403 | Pass |
| QA-47 | Alice, New request | Start 21 Dec 2026 (yesterday) | "Start date can't be in the past." under Start date; picker starts at today | As expected | Pass |
| QA-48 | Alice, New request | 30 Dec 2026 – 4 Jan 2027 | "Requests can't span two calendar years…" under End date | As expected | Pass |
| QA-49 | Alice has approved leave 4–6 Jan 2027 | Request 5 Jan 2027 | "These dates overlap your approved request for 4 Jan 2027 – 6 Jan 2027." under Start date | As expected | Pass |
| QA-50 | Alice has 10 days left in 2027 | Annual 1–15 Mar 2027 (11 days); then switch to Unpaid | Warning before submit; error stating 10 days left; unpaid shows no allowance message | As expected | Pass |
| QA-51 | Alice, pending request | Cancel using keyboard only | Dialog opens on "Keep request"; Esc returns focus; after confirming: banner, status Cancelled, history entry | As expected | Pass |
| QA-52 | Request already cancelled | Cancel again (API) | 409 "This request has already been cancelled." | 409 | Pass |
| QA-53 | Same request open as Alice and as Maya | Maya approves, then Alice cancels | Alice sees "This request has already been approved."; page shows Approved | As expected | Pass |
| QA-54 | Alice's allowance lowered after submitting 5 days | Maya approves | 409 with days-left message; request stays Pending | As expected (allowance restored afterwards) | Pass |
| QA-55 | Alice signed in | Switch balance year; submit 2 days in 2027 | 2027 pending +2, remaining −2; 2026 unchanged | As expected | Pass |
| QA-56 | Any | ~200-year date range (API) | 400, not 500 | 400 (`test_huge_range_gives_400_not_500`) | Pass |
| QA-57 | Phone width | Year switcher and form warning | No overlap | As expected | Pass |

Backend automated tests at this checkpoint: **84 passing** (`docker compose exec backend python manage.py test core`).

### Defects, fixes and retests

| ID | Defect | Fix | Retest |
|---|---|---|---|
| D1 | Docker Desktop install failed: Windows "Virtual Machine Platform" not enabled | `wsl --install` in admin PowerShell, restart, reinstall | `docker --version` works |
| D2 | Repository inside OneDrive (sync/file locks, space in user path) | Re-cloned to `C:\dev\leave-management` | Docker build and run work |
| D3 | Project notes said only the frontend needs a rebuild; backend code is also copied into its image, so tests could run stale code | Notes updated: rebuild backend before running tests | Tests reflect latest code |
| D4 | Employee balance showed the current year (2026) while the seeded requests are in January 2027, so Alice appeared to have used nothing | Year switcher (this year / next year) on My requests; `?year=` on the balance API (#9) | Retested: 2026 shows 20/20, 2027 shows 10 left — **Closed** |
| D5 | A date range of roughly 125+ years overflows the `working_days` column and the API returns 500 | R3 (same calendar year) is checked before days are counted (#9) | Regression test returns 400 — **Closed** |
| D6 | The cancel confirmation dialog first focused the destructive "Cancel request" button, so a stray Enter would cancel | Dialogs without fields now start on the safe button ("Keep request") (#9) | Browser recheck: focus starts on "Keep request" — **Closed** |

---

## 7. Limitations and known gaps

_Updated during delivery; final list in #13._

- Public holidays are not modelled; working days are Monday–Friday.
- The backend runs Django's development server inside the container (suitable for local review, not production).
- No sign-in rate limiting.
- Managers cannot request their own leave (no second-level approver) — recorded as idea #20.
- Rules apply to new requests and decisions; data created before a rule existed (or changed directly in the database) is not re-validated.
- Employees cannot cancel leave once it is approved (Q10) — recorded as idea #18.
- Django admin is reachable at http://localhost:8000/admin/ (staff only; no seeded user is staff).
- Port 8000 is published, so the API can also be called directly without Next.js; the same session and CSRF rules apply.

---

## 8. Effort and AI use

_Updated at the end of delivery._

| Date | Work | Approx. time |
|---|---|---|
| 2026-12-20 | Brief analysis, plan, README §1, repository | ~2 h |
| 2026-12-20/21 | Labels, 21 issues, project board | ~1.5 h |
| 2026-12-21 | Docker/WSL installation and environment fixes | ~1 h |
| 2026-12-21 | #2–#5 implementation, testing and commits | _to be completed_ |
| 2026-12-21 | #6 employee requests and #7 manager review, including manual checks | ~2 h |
| 2026-12-22 | #8 access audit, #9 business rules, pull request #22 and manual checks | _to be completed_ |

**AI tools:** Claude (chat) for planning, issue breakdown, the Docker skeleton, data model and seed (tested against PostgreSQL before use), and per-issue prompts; Claude Code in VS Code for implementing #5 onward and running tests and curl checks. **My checks:** reviewed each diff before accepting, ran Docker and the test suite locally, carried out the manual browser checks above, and made every commit.