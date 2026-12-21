# CLAUDE.md — project context for Claude Code

## What this is
Take-home assessment for Grubbs Co. (Product Full Stack Engineer): a leave-management web app.
Employees request time off, managers approve/reject, employees see the saved outcome and history.
Reviewers grade product thinking, UX, full-stack reliability AND process evidence (plan, decision log,
task board, incremental commits, one PR, QA table, honest README). The developer (Yasheer) must be able
to explain every line at interview, so keep code simple, readable and commented where non-obvious.

## Stack
- `backend/` — Django 6.1 + Django REST Framework, app `core`. Custom user model `core.User` (email login,
  `role` EMPLOYEE/MANAGER, `manager` FK, `annual_allowance`). Models: `LeaveRequest`, `LeaveRequestEvent`.
- `frontend/` — Next.js 16 (App Router, TypeScript, client components). Plain CSS in `app/globals.css`
  (design tokens + `.card`, `.btn`, `.field`, `.alert` classes) — reuse them, no UI library.
- PostgreSQL 16. Everything runs via root `compose.yaml`.
- Auth: Django session auth. Browser calls `/api/*` on localhost:3000; Next.js rewrites proxy to Django,
  so cookies/CSRF are same-origin. Frontend helper: `frontend/lib/api.ts` (`api()` adds X-CSRFToken,
  throws `ApiError` with `.message` and `.fieldErrors`). Auth context: `components/AuthProvider.tsx`.
  Signed-in page frame + role guard: `components/AppShell.tsx`.

## Commands (Windows PowerShell, repo root)
- Start: `docker compose up --build`   · Stop: `docker compose down`
- Destructive reset (deletes DB): `docker compose down -v`
- Backend tests: `docker compose exec backend python manage.py test core`
- New migration: `docker compose exec backend python manage.py makemigrations core`
- DB check: `docker compose exec db psql -U leave -d leave -c "<sql>"`
- Migrations + `seed_demo` run automatically on backend start (see `backend/entrypoint.sh`).
- Frontend changes need a rebuild: `docker compose up --build frontend`.

## Demo users (synthetic) — password `LeaveDemo!2026`
maya.manager@grubbs.test (manages Alice, Ben) · omar.manager@grubbs.test (manages Chloe)
alice.employee@grubbs.test · ben.employee@grubbs.test · chloe.employee@grubbs.test

## Conventions
- API URLs have NO trailing slash (`APPEND_SLASH = False`), e.g. `/api/leave-requests/12/approve`.
- Default DRF permission is IsAuthenticated. Access control lives in the backend (querysets scoped
  to the user), never only in the UI. Objects a user may not see → 404, not 403. Wrong role for an
  action → 403.
- Business rules are listed in README §1.4 (R1–R13, A1–A6). Reference rule IDs in code comments
  and tests (e.g. `# R5: no overlap`).
- Server is the source of truth for working days (`core.models.count_working_days`) and status.
- State changes go through one place, inside `transaction.atomic()` with `select_for_update()`,
  and always write a `LeaveRequestEvent`.
- Every new endpoint/rule gets backend tests (`backend/core/test_*.py`). Run them before finishing.
- UI: every screen handles loading, empty, error and success states; labels on all inputs;
  keyboard-accessible; confirmation before irreversible actions; clear error messages from the API.
- Do not edit README §1 (initial plan). Record changes in README §1.10 "Plan changes" and decisions
  in §2 "Decision log" (date, decision, rationale, user impact, verification).
- Never commit `.env`. Never add real personal data or secrets.

## How to work with me
1. Before coding, briefly state your plan for the issue and any assumption you're making.
2. Make focused changes for the one issue asked about — no unrelated refactors.
3. Run the backend tests (and rebuild/check the frontend if touched) and report the results honestly.
4. Finish with: files changed, how to verify manually, suggested commit message referencing the
   issue number (e.g. `feat: employee request form and list (#6)`), and any decision-log entry to add.
5. Do not commit or push unless I ask.
