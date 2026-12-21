# Leave Management — Grubbs Co. take-home assessment

A web application where employees request time off, managers approve or reject requests, and employees can return later to see the saved outcome and its history.

> **Status:** planning complete — implementation not started (2026-12-20).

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

_Changes from the initial plan are listed here with date and reason._

| Date | Change | Reason |
|---|---|---|
| | | |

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

| 2026-12-21 | Django sessions (10-hour, HttpOnly, SameSite=Lax cookie) instead of browser-stored tokens; CSRF also enforced on login; one generic error for failed sign-ins | Page scripts cannot read the session cookie, and logout ends the session on the server. DRF skips CSRF for anonymous users, so login needs an explicit check. A generic error does not reveal which emails have accounts | Users stay signed in for a working day; a failed sign-in does not say whether the email or password was wrong | `core/test_auth.py` (7 tests); curl through the proxy: 403 before login, 200 after, 403 after logout |
---

## 3. Task tracking and evidence

- Task board: _link to GitHub Project_
- Initial plan screenshot: _docs/evidence/…_
- Progress screenshots: _docs/evidence/…_
- Pull request: _link_

---

## 4. Setup guide

_To be completed during delivery._

---

## 5. Product rules as implemented

_To be completed — confirms which rules from 1.4 shipped._

---

## 6. QA record

| ID | Scenario / preconditions | Steps / test data | Expected result | Actual result | Status |
|---|---|---|---|---|---|
| | | | | | Not tested |

### Defects, fixes and retests

| ID | Defect | Fix | Retest |
|---|---|---|---|
| | | | |

---

## 7. Limitations and known gaps

_To be completed._

---

## 8. Effort and AI use

_To be completed: approximate time, tools used, what AI contributed, how output was checked._
