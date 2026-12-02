# Project: Accountability Platform (working name)

## 1. What this product is
A web platform where people state a learning goal (initially tech skills), get an
AI-generated roadmap (4 weekly sprints -> daily tickets of 30-60 min), and report
every 1-2 days to an assigned SCRUM MASTER (mentor) who reviews, cross-questions,
approves/rejects work, schedules sessions/demos, and manages the task board.
Tone: warm, casual, firm. NOT a stiff corporate tool. Quality bar: commercial-grade.
Video calls happen outside the platform (Meet/Jitsi link). No video, no course content.

## 2. Roles (enforced on the BACKEND only; UI hiding is cosmetic)
- USER: sees and changes only their own data.
- SCRUM_MASTER: sees only users currently assigned to them (via active Assignment).
- ADMIN: full access. Scrum Masters are created and assigned internally; there is
  NO public "become a mentor" flow anywhere in UI, copy or API.
Design roles so more Scrum Masters can be added later without refactoring.

## 3. Stack (change only after discussing with me)
- Backend: Python, Django + Django REST Framework, PostgreSQL.
- Frontend: Next.js (App Router) + React + TypeScript (strict), Tailwind + shadcn/ui.
- Data fetching: TanStack Query. Forms: react-hook-form + zod.
- API contract: OpenAPI generated from DRF (drf-spectacular) -> TS types generated
  into the frontend. Never hand-write API types that the schema can generate.
- LLM: single provider behind a thin service interface (`ai/services`). Swappable.
- Background work: Django management commands run by a scheduler/cron. Do NOT add
  Celery/Redis unless I approve it.
- Always check current docs via the docs MCP before using any library API. Do not
  guess APIs from memory.

## 4. Repo layout
/backend
  config/            settings split: base.py, dev.py, prod.py, test.py
  apps/
    accounts/        user model, auth, profile, role
    goals/           goals, roadmaps, sprints
    board/           tasks, subtasks, labels, comments, activity trail
    checkins/        daily reports + proof
    mentoring/       assignments (history), switch requests, reviews, demos
    sessions/        scheduled sessions, attendance, notes, action items
    chat/            threads, messages
    notifications/   in-app + email, reminders
    ai/              LLM client, prompts, roadmap + minutes-of-meeting services
    core/            base models, permissions, pagination, throttles, utils
  Each app: models.py, services.py (business logic), selectors.py (read queries),
  serializers.py, views.py, permissions.py, urls.py, tests/
/frontend
  src/app/           routes (thin; no business logic)
  src/components/ui/ shadcn primitives only
  src/components/    feature components
  src/features/      per-feature hooks, api calls, types
  src/lib/           api client, utils, i18n, constants
  src/styles/        design tokens
/docs                decisions.md (Decision Log), api notes, runbooks

## 5. Architecture rules
- Views are thin: parse -> permission check -> call service/selector -> serialize.
- Business rules (at-risk logic, approval flow, switching mentor, level-up,
  streak) live in `services.py` as plain functions with tests. Never in views,
  serializers or React components.
- Read queries live in `selectors.py` and are ALWAYS scoped by the requesting
  user's role (see Section 6). No unscoped `Model.objects.all()` in any view.
- Multi-step writes use `transaction.atomic()`. Side effects (email, notifications)
  fire after commit (`transaction.on_commit`).
- Avoid N+1: use select_related / prefetch_related; add tests with
  assertNumQueries on list endpoints.
- No business logic in Django signals. Explicit service calls only.

## 6. Security rules (non-negotiable)
Authorization
- Default permission class = IsAuthenticated. Every view declares its permission
  explicitly. No endpoint is public unless listed here: health check, login,
  signup, password reset.
- Object-level access via scoped querysets:
  USER -> own rows; SCRUM_MASTER -> rows of users with an ACTIVE assignment to
  them; ADMIN -> all. Out-of-scope objects return 404 (not 403) to avoid leaking
  existence.
- Never trust IDs/roles/user fields sent from the client. Derive the user from the
  session. Use explicit serializer fields (never `fields = "__all__"`), and mark
  server-owned fields read-only (owner, status transitions, assignment, role).
- Use UUIDs as public identifiers. No sequential IDs in URLs.
Auth/session
- Auth tokens/sessions in httpOnly + Secure + SameSite cookies. NEVER store tokens
  in localStorage/sessionStorage. CSRF protection stays ON.
- Use Django's password hashing and validators; rate-limit login, signup, password
  reset. Email verification before sensitive actions.
Input/Output
- Validate everything server-side (DRF serializers + model constraints). Zod on the
  client is for UX only.
- Never use raw SQL with string formatting. Use the ORM or parameterized queries.
- Render user content as text. No `dangerouslySetInnerHTML` without sanitization
  and my approval. Links from users: validate scheme (http/https only).
- Chat/proof attachments in MVP = links and text only. No file uploads until I ask.
Config/Infra
- Secrets only in environment variables. Never commit secrets, never log them.
  Keep `.env.example` up to date.
- DEBUG off in prod. ALLOWED_HOSTS, CORS (explicit origins only), CSRF trusted
  origins, HSTS, secure cookies configured in prod settings.
- Run `manage.py check --deploy` before any deploy.
- Rate limiting (DRF throttling) on: auth, AI endpoints, chat send, check-in
  submit. AI endpoints also get per-user daily quotas and max input length.
- Dependencies: pin versions, commit lockfiles, no unvetted packages. Ask before
  adding any new dependency.
Privacy
- Store minimum personal data. Don't log PII or message bodies. Admin/mentor
  access to user data is for coaching only; every mentor view of a user is
  covered by an active assignment.

## 7. Data model rules
- Every table: UUID pk, created_at, updated_at (UTC, timezone-aware).
- Store user timezone (default Asia/Kolkata); convert only at the edges.
- Mentor assignment is a HISTORY table (user, mentor, started_at, ended_at, reason).
  DB constraint: at most one active assignment per user (partial unique index).
  Switching = close the current row + open a new one, in one transaction.
  Never overwrite or delete history. Tasks, comments and reviews keep the mentor
  who authored them.
- Task status changes and reviews are recorded in an append-only activity trail
  (who, what, from, to, when). Soft-delete user content; hard delete only via
  explicit admin/data-removal flow.
- Use DB constraints (unique, check, FK, not null) for invariants, not just app
  code. Index every FK and every field used in filters/ordering (e.g. user+status,
  mentor+due_date, thread+created_at).
- Migrations: one logical change each, reviewed before apply, never edit an applied
  migration, never run destructive migrations without my approval. Prefer
  expand -> backfill -> contract for risky changes.
- Seed/demo data command exists (`seed_demo`) and works on an empty dev DB.

## 8. API conventions
- REST under `/api/v1/`. Plural nouns, consistent verbs. Actions with side effects
  are explicit sub-routes (e.g. `/tasks/{id}/request-review`, `/approve`, `/reject`).
- Cursor or page-number pagination on every list endpoint. Max page size capped.
- Consistent error shape: `{code, message, fields?}`. Stable machine-readable
  codes. No stack traces or internals in responses.
- Filtering/ordering via explicit allow-lists.
- Idempotent where it matters (check-in submit, mark-done) to be safe for
  retries/double taps.
- Any API change = regenerate OpenAPI schema + TS types in the same commit.

## 9. Domain rules (must be unit-tested)
- Report cadence per user: daily or every 2 days. "At risk" when a report is overdue
  beyond cadence + grace window (defined in one constants file, in user timezone).
- Task flow: Todo -> Doing -> Review requested -> Approved | Changes requested ->
  Done. Only the assigned Scrum Master (or admin) may approve/reject. User may
  mark "ready for review", not "approved".
- Scrum Master can: create/edit/split/reassign tasks for assigned users, comment
  and cross-question (threaded), request demos, schedule/log sessions, write notes.
- Mentor switch: user requests -> admin approves -> assignment history updates;
  open tasks stay with the user; old mentor loses access immediately after the
  switch.
- Streak and level are computed by one service from check-ins/approved tasks, not
  scattered across code.
- AI outputs (roadmap, action items) are DRAFTS: validated against a schema, shown
  to the user/mentor for edit, never auto-applied silently. Keep prompts in
  `ai/prompts/`, versioned. Log model, prompt version and token usage (no PII).
  Handle LLM timeouts/failures with a graceful fallback; UI never hangs.

## 10. Frontend rules
- TypeScript strict. No `any` without a comment explaining why.
- Server state via TanStack Query only; no duplicating server data into global
  state. Optimistic updates for task moves, check-in submit, chat send, with
  rollback + toast on failure.
- EVERY screen implements: loading (skeleton, same layout as final content),
  empty (friendly, with a next action), error (clear message + retry), success.
- Mobile-first. Breakpoints via Tailwind. No horizontal scroll, no layout shift
  (reserve space for images/skeletons), min touch target 44px.
- Task board: drag-and-drop on desktop (accessible, keyboard-capable); on mobile
  use tap-to-move / bottom-sheet quick actions instead of relying on drag.
- Use only design tokens (color, spacing, radius, shadow, motion) from
  `src/styles/tokens`. No hard-coded hex values or magic spacing. Dark + light
  theme from day 1.
- Accessibility: semantic HTML, visible focus, labels, contrast AA, respects
  `prefers-reduced-motion`, keyboard navigable.
- i18n-ready: no hard-coded user-facing strings in components (use message files),
  Devanagari-capable font. English first, Hindi later.
- Images via `next/image`, optimized; audio is lazy-loaded and never autoplays.
- Performance budget: LCP < 2.5s on mid-range Android over 4G, CLS < 0.1, keep
  JS bundles lean (dynamic import heavy pieces like the board DnD).
- Route-level error boundaries and a global not-found page. No white screens.

## 11. Testing and quality gates
- Backend: pytest + pytest-django. REQUIRED tests: permissions for every endpoint
  (user A vs user B, mentor vs unassigned user, ex-mentor after switch, anonymous),
  at-risk logic, task approval flow, assignment switch history, AI service
  failure handling.
- Frontend: component tests for critical flows; Playwright e2e for: login,
  onboarding, create roadmap, move task, daily check-in, mentor review.
- Lint + format: ruff, mypy (or pyright) for backend; ESLint + Prettier +
  `tsc --noEmit` for frontend.
- CI runs lint, typecheck, tests, build on every PR. Do not merge red.
- Pre-commit hooks for lint/format/secret scanning.

## 12. Observability
- Structured JSON logs with request id. Health endpoint `/api/health` (checks DB).
- Error monitoring (Sentry free tier) on both sides, with PII scrubbing.
- Log business events (check-in submitted, review done, switch approved), not
  content.

## 13. Git and workflow
- Small commits, conventional messages (feat:, fix:, chore:, test:, docs:).
- One feature per branch. Never commit directly to main.
- Update `docs/decisions.md` for any architecture or scope decision.

## 14. How you (the agent) must work
1. Before coding, restate the task, list files you'll touch, and flag assumptions.
   If ambiguity affects data model, permissions or security, ASK first.
2. Prefer the simplest thing that is correct and secure. No speculative features,
   no premature abstraction, no new dependencies without asking.
3. Write the tests together with the code. Run lint, typecheck and tests before
   saying "done".
4. After any new/changed endpoint, run the permission-review skill.
5. After any new/changed screen, run the ui-states skill and check mobile + desktop
   widths using the browser MCP.
6. Finish with: what changed, how to test manually, risks/open questions.
7. Never print or invent secrets. Never touch prod config or data.

## 15. NEVER do
- Never skip backend permission checks because "the UI already hides it".
- Never use `fields="__all__"`, unscoped querysets, or `AllowAny` on data endpoints.
- Never store tokens in localStorage. Never disable CSRF/CORS protections to "make
  it work".
- Never put business logic in views, serializers, signals or components.
- Never edit applied migrations or run destructive DB commands unasked.
- Never hard-code colors/spacing, or ship a screen without loading/empty/error states.
- Never add features outside MVP scope (payments, native apps, call recording,
  social feed, public mentor marketplace). Park them in docs/decisions.md.
- Never expose that Scrum Master onboarding exists to normal users.

## 16. Definition of Done
Feature works on mobile + desktop - permission tests pass - UI states complete -
OpenAPI + TS types regenerated - lint/typecheck/tests/build green - migration
reviewed - manual test steps written - decisions.md updated.