# Leave Management — Grubbs Co. take-home assessment

A web application where employees request time off, managers approve or reject requests, and employees can return later to see the saved outcome and its history.

> **Status (2026-12-21):** in progress. Done: plan (#1), Docker skeleton (#2), data model + migrations (#3), seed data (#4), authentication (#5). In progress: employee request flow (#6). Not started: #7–#13. Sections 4–8 are updated at checkpoints during delivery.

**Quick links:** [Task board](https://github.com/users/yasheers/projects/1) · [Issues](https://github.com/yasheers/leave-management/issues) · [Commit history](https://github.com/yasheers/leave-management/commits/main) · Pull request: _added with #9_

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

---

## 3. Task tracking and evidence

- **Task board:** [Leave Management delivery](https://github.com/users/yasheers/projects/1) — columns *Ideas / Not implemented*, *Todo*, *In progress*, *Done*. Ideas that were considered but not built are kept in the first column (#14–#21).
- **Issues:** #1–#13 are the ordered delivery tasks (each with outcome, completion check and dependencies); #14–#21 are ideas.
- **Initial plan evidence:** `docs/evidence/2026-12-21-initial-board.png` (board before implementation) and the commit history showing the plan committed before any code.
- **Progress evidence:** further dated board screenshots in `docs/evidence/`.
- **Pull request:** _added with #9_.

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
| A6 Identity and role come from the server session | Implemented (#5) |
| R1 End date ≥ start date | Database constraint in place (#3); API validation in #6 |
| R13 Every state change recorded | Model in place (#3) |
| All other rules | Planned (#6–#9) |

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

Backend automated tests at this checkpoint: **13 passing** (`test core`).

### Defects, fixes and retests

| ID | Defect | Fix | Retest |
|---|---|---|---|
| D1 | Docker Desktop install failed: Windows "Virtual Machine Platform" not enabled | `wsl --install` in admin PowerShell, restart, reinstall | `docker --version` works |
| D2 | Repository inside OneDrive (sync/file locks, space in user path) | Re-cloned to `C:\dev\leave-management` | Docker build and run work |
| D3 | Project notes said only the frontend needs a rebuild; backend code is also copied into its image, so tests could run stale code | Notes updated: rebuild backend before running tests | Tests reflect latest code |

---

## 7. Limitations and known gaps

_Updated during delivery; final list in #13._

- Public holidays are not modelled; working days are Monday–Friday.
- The backend runs Django's development server inside the container (suitable for local review, not production).
- No sign-in rate limiting.
- Managers cannot request their own leave (no second-level approver) — recorded as idea #20.

---

## 8. Effort and AI use

_Updated at the end of delivery._

| Date | Work | Approx. time |
|---|---|---|
| 2026-12-20 | Brief analysis, plan, README §1, repository | ~2 h |
| 2026-12-20/21 | Labels, 21 issues, project board | ~1.5 h |
| 2026-12-21 | Docker/WSL installation and environment fixes | ~1 h |
| 2026-12-21 | #2–#5 implementation, testing and commits | _to be completed_ |

**AI tools:** Claude (chat) for planning, issue breakdown, the Docker skeleton, data model and seed (tested against PostgreSQL before use), and per-issue prompts; Claude Code in VS Code for implementing #5 onward and running tests and curl checks. **My checks:** reviewed each diff before accepting, ran Docker and the test suite locally, carried out the manual browser checks above, and made every commit.