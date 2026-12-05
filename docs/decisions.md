# Decision Log

## 2026-12-02 — Step 1: Project Foundation

- **Roles**: `USER`, `SCRUM_MASTER`, `ADMIN` stored as `User.role` (server-side
  only; never trusted from client payloads). Terminology follows AGENTS.md
  (SCRUM_MASTER), not the "MENTOR" wording in the Step 1 brief.
- **Auth**: Django session auth in httpOnly cookies (no JWT/localStorage) per
  AGENTS.md §6. Email/password via custom DRF endpoints on
  `django.contrib.auth`; Google OAuth via `django-allauth` classic browser
  redirect flow (no headless) — simplest secure path to a Django session.
- **CORS**: `django-cors-headers` with explicit env-driven origins and
  `CORS_ALLOW_CREDENTIALS=True`, because the SPA on :3000 calls the API on
  :8000 cross-origin with cookies.
- **Mentor assignment**: history table (`MentorAssignment`) with a partial
  unique constraint enforcing at most one active (`ended_at IS NULL`) row per
  user at the DB level, per AGENTS.md §7.
- **API types**: OpenAPI schema via `drf-spectacular`; TypeScript types
  generated with `openapi-typescript` (`npm run generate:types`). No
  hand-written API types.
- **App scope**: only `core`, `accounts`, `mentoring` Django apps created in
  Step 1; remaining AGENTS.md apps deferred until their features land.
- **Test DB**: pytest uses sqlite in-memory (`config.settings.test`) for
  speed; the partial-unique constraint is sqlite-compatible. Dev/prod use
  PostgreSQL.
- **Google OAuth**: allauth 65 stores OAuth client credentials in the
  `SocialApp` DB table, not settings — `manage.py configure_google_app`
  upserts it from `GOOGLE_OAUTH_*` env vars (idempotent).
- **Deferred**: chat, sessions, board, AI roadmap, file uploads — out of
  Step 1 scope per brief.

## 2026-12-03 — Step 2.1: Goal Onboarding

- **Goal model** lives in a new `apps.goals` Django app (per AGENTS.md §4).
  `Goal.status` is `DRAFT`/`ACTIVE`; a partial unique constraint enforces at
  most one ACTIVE goal per user. `POST /api/v1/goals/` always creates ACTIVE —
  a submitted onboarding goal is live; DRAFT is reserved for future
  roadmap-generation flows. `status` and `user` are server-owned (never
  writable via the API).
- **Endpoints** (under the mandatory `/api/v1/` prefix): `GET`/`PATCH`
  `/api/v1/goals/me/` and `POST` `/api/v1/goals/`. `/me/` always means the
  caller's own goal — no cross-user goal access was invented for
  SCRUM_MASTER/ADMIN, matching the established authorization policy.
  Duplicate ACTIVE goal → `409 {code: "goal_already_exists"}`; missing goal
  → `404 {code: "not_found"}`.
- **Frontend**: `/onboarding` route inside the `(app)` shell, reachable via a
  new "My Goal" nav item (USER role only). Compact single-page form
  (react-hook-form + zod) with radio-chip choice groups; loads the existing
  goal via `GET /goals/me/` and PATCHes it, otherwise POSTs. Success state
  auto-navigates to `/dashboard` after ~1.6s with a manual button too.
- **API types**: OpenAPI schema regenerated via `manage.py spectacular`
  (test settings) + `openapi-typescript`; frontend uses generated
  `components["schemas"]` types — no hand-written API types.

## 2026-12-03 — Known issue: dev-only `performance.measure` overlay error

- Symptom: intermittent `Failed to execute 'measure' on 'Performance':
  '<Page> [Prerender]' cannot have a negative time stamp` in the dev overlay
  (seen on DashboardPage and MentorPage, not onboarding-specific).
- Root cause: upstream React dev performance-tracks bug — aborted prerender
  renders leave `childrenEndTime` negative and React calls
  `performance.measure` with it. Tracked as vercel/next.js#86060 and
  react/react#37563 (open); affects next@16.5.0 / react@19.3.1. Dev-only —
  production builds exclude the code path; pages still render correctly.
- Decision: leave as-is (user-approved). Re-check after future Next/React
  upgrades. If it becomes noisy, `next dev --webpack` is the smallest safe
  mitigation; do NOT patch `performance.measure` (would hide real bugs).

## 2026-12-03 — Step 2.2: Local AI Roadmap Engine (Ollama)

- **New `apps.ai` Django app**: thin Ollama HTTP client (`client.py`),
  versioned prompt (`prompts/roadmap.py`, currently `roadmap-v3`) and a
  strict validate/normalize service (`services.py`). No LangChain, no
  background workers, no cloud fallback — Django is the only component
  that talks to Ollama; the endpoint is env-configured
  (`OLLAMA_BASE_URL`, `OLLAMA_MODEL`, `OLLAMA_TIMEOUT_SECONDS`) and never
  exposed to the browser.
- **Model**: `gemma3:1b` is the default `OLLAMA_MODEL`. Chosen after
  benchmarking installed models on this CPU-only host: `llama3.1:8b`
  took >3 min for a trivial completion, `gemma3:4b` ~25 s cold,
  `gemma3:1b` ~11 s and produced schema-valid roadmaps in ~3.5 min.
  Output quality is modest — swap `OLLAMA_MODEL` for a larger model on
  better hardware.
- **Structured output**: Ollama's `format` accepts a JSON schema
  (v0.30.x), so decoding is grammar-constrained to the roadmap shape —
  small models no longer drop required fields. `num_ctx` is pinned to
  16384 because Ollama's 4096 default would silently truncate the JSON.
- **Draft-then-approve persistence**: `Roadmap.draft` (JSONField) holds
  the validated payload while DRAFT; Sprint/RoadmapTask rows are only
  created inside `transaction.atomic` on approve. Partial unique
  constraints enforce one DRAFT per user and one APPROVED per goal;
  regeneration deletes only drafts, never approved roadmaps.
- **Normalization over rejection**: the validator still rejects wrong
  types, missing fields, bad sprint/task counts and absurd effort values,
  but deterministically normalizes (a) task `day` into the sprint's
  7-day window and (b) `estimated_minutes` down to the user's daily/weekly
  budget (1.5x tolerance caps). One correction retry, then a controlled
  `502 roadmap_generation_failed`; Ollama down/timeout → `503
  ollama_unavailable`. Malformed output is never persisted.
- **Endpoints**: `POST /api/v1/roadmaps/generate/` (throttled, `ai`
  scope 10/hour), `GET`/`PATCH /api/v1/roadmaps/me/`, `POST
  /api/v1/roadmaps/{id}/approve/`. All owner-scoped; cross-user → 404.
  Approve is idempotent; a second approved roadmap per goal → 409.
- **Frontend**: `/dashboard` now hosts `RoadmapSection` (generate →
  review → approve) with loading/empty/error/success states; PATCH
  draft-edit endpoint exists but no editor UI yet (next step).
- **Known limitation**: on CPU-only hardware a generation takes
  ~3-8 min and timed-out Ollama requests keep running server-side,
  serializing later requests. `OLLAMA_TIMEOUT_SECONDS` defaults to 600;
  consider a GPU or smaller task counts for production use.

## 2026-12-03 — Step 2.3: MVP Task Board

- **New `apps.board` Django app** owns the task-board API but reuses the
  existing `goals.RoadmapTask`/`Sprint`/`Roadmap` models — no duplicate
  task model, no new tables, no migration.
- **Endpoints** under `/api/v1/tasks/`: `GET /` (paginated, filters
  `?sprint=<uuid>`, `?status=<STATUS>`), `GET /{id}/`, `PATCH /{id}/`.
  Every queryset is scoped to `sprint__roadmap__user=request.user` AND
  `roadmap.status=APPROVED`; anything else → 404.
- **Writable fields**: `status` (validated transitions), `title`,
  `description`, `estimated_minutes`, `acceptance_criteria`. Sprint,
  roadmap, day/order, depends_on and ownership are server-owned and
  silently ignored if sent.
- **Transitions** (user-controlled): TODO→IN_PROGRESS;
  IN_PROGRESS→{TODO,REVIEW}; REVIEW→{IN_PROGRESS}; DONE is terminal for
  users. REVIEW→DONE deliberately omitted — reserved for mentor approval
  (next step). Violations → `400 invalid_status_transition`.
- **Frontend**: dedicated `/board` route (USER role) with a 4-column
  board (To Do / In Progress / Review / Done), mobile column-filter chips
  instead of drag-and-drop, task detail in a Sheet with transition
  buttons, optimistic status updates with rollback.
- **Deferred**: mentor approve/reject (REVIEW→DONE), task activity
  trail, drag-and-drop, manual task creation — per step scope.

## 2026-12-03 — Task Board UX: Kanban + Drag & Drop

- Added `@dnd-kit/core@6.3.1` (only dependency) for pointer/keyboard
  drag-and-drop on `/board`. Columns are droppable zones; cards draggable
  with an overlay and `isOver` drop highlight.
- Drops are validated client-side against the same transition map as
  `apps/board/services.py` (DONE and invalid targets are not droppable
  outcomes); the PATCH endpoint remains authoritative — no bypass.
- Optimistic updates reuse `useUpdateTask`; per-card pending set prevents
  duplicate concurrent updates; failures roll back via the mutation's
  `onError` snapshot and surface `board.updateError`.
- Added `RoadmapTask.priority` (LOW/MEDIUM/HIGH, default MEDIUM) —
  user-editable via PATCH and the detail sheet; shown as a badge on cards.
  Migration `goals.0003`.
- Manual "Move to" buttons retained in the detail sheet as the accessible
  path (keyboard + mobile); mobile keeps single-column filter chips.

## 2026-12-03 — Daily Check-in MVP (Step 2.4)

- New `apps/checkins` app. `CheckIn` model: user FK, report_date,
  yesterday_accomplishments, today_plan, blockers, proof_url; unique
  (user, report_date) at DB level. Late past-date reports allowed;
  future dates rejected against the user's local date (user.timezone).
- API `/api/v1/checkins/`: GET list (role-scoped: USER own, SCRUM_MASTER
  active-assigned only, ADMIN all; `?date=` filter), POST create
  (409 `checkin_exists` on duplicate), GET `today/` (empty ->
  `{"checkin": null}`), GET/PATCH `{id}/` (PATCH user-only; mentors/
  admins read-only via scoped detail selector).
- Duplicate handling uses a savepoint in services so IntegrityError maps
  to 409 without poisoning the request transaction.
- Frontend: `CheckinSection` on `/dashboard` — RHF+zod form, date picker
  (max today), late-report badge, existing-report auto-load for editing,
  success/error notices, recent-history list. No streaks, reminders,
  mentor feedback, or notifications (out of scope).

## 2026-12-03 — Check-in report-date window + mentor scope revision

- `report_date` window: today through today-90 days inclusive
  (`MAX_REPORT_AGE_DAYS = 90`); future and >90-day-old dates rejected with
  400. "Today" uses the server's configured timezone
  (`timezone.localdate()`), not per-user tz. Frontend date input enforces
  the same min/max.
- SCRUM_MASTER check-in access removed until the assignment workflow
  exists: list returns empty, detail returns 404. ADMIN keeps full read.
  Model keeps `user` FK so mentor visibility can be added later without
  schema changes.

## 2026-12-03 — Step 2.5: Admin & Mentor Management MVP

- **Admin API** under `/api/v1/admin/` (all `IsAdmin`, out-of-scope → 404):
  `GET users/` (filters `?role=`, `?mentor=`), `GET users/{id}/` (goal,
  approved-roadmap summary, active assignment + full history),
  `GET users/{id}/checkins/`, `GET mentors/`, `POST mentors/`,
  `GET assignments/` (`?user=`/`?mentor=`), `POST assignments/create/`,
  `POST assignments/end/`.
- **Mentor provisioning**: `POST /api/v1/admin/mentors/` creates a
  SCRUM_MASTER user + `MentorProfile` via `services.create_scrum_master`
  with a `secrets.token_urlsafe` temporary password returned **once** in
  the response (never logged/stored plaintext). No public signup path can
  select the role (`RegisterSerializer` has no role field). Known
  limitation: no forced password-change flow exists yet — flagged for a
  later step rather than inventing insecure behaviour.
- **Assignment rules** enforced in `assign_mentor`: mentor must be
  SCRUM_MASTER with a MentorProfile; target must have role USER; no
  self-assignment; one active row per user (partial unique constraint);
  reassign closes old + opens new in one transaction. Only ADMIN reaches
  these endpoints — mentors cannot self-assign.
- **Mentor API** under `/api/v1/mentor/` (`IsScrumMaster` + queryset
  scoping): `GET assigned-users/` (goal title, last check-in date,
  pending-review count), `GET users/{id}/` (goal, roadmap summary, 10
  recent check-ins, REVIEW tasks — 404 unless actively assigned),
  `GET review-tasks/` (REVIEW tasks across all current mentees).
- **Check-in scoping revised**: SCRUM_MASTER now reads check-ins of users
  with an ACTIVE assignment only (list + detail); access ends when the
  assignment closes — supersedes the "mentor sees nothing" revision above.
- **Task review**: `POST /api/v1/tasks/{id}/approve/` (REVIEW→DONE) and
  `POST /api/v1/tasks/{id}/request-changes/` (REVIEW→IN_PROGRESS). Reviewer
  resolution in `board.selectors.task_for_reviewer`: ADMIN → any task;
  SCRUM_MASTER → only tasks of actively assigned users; USER → 404. The
  user PATCH path still cannot reach DONE.
- **Frontend**: `/admin` (users/mentors tabs, mentor create form showing
  the temp password once, role filter) + `/admin/users/[id]` (goal,
  roadmap summary, assign/reassign/unassign, assignment history, check-in
  history). `/mentor` (pending review queue with approve/request-changes,
  assigned-users list) + `/mentor/users/[id]` (goal, roadmap, reviews,
  recent check-ins). Server-side role guards retained; all data scoped by
  the backend.

## 2026-12-04 — User-defined goal duration + duration-aware roadmap

- **`Goal.target_duration_days`** (PositiveIntegerField, default 30,
  DB check 1–365). Existing rows backfill to 30 via the migration
  default; approved roadmaps are untouched.
- **API input**: `GoalWriteSerializer` accepts `target_duration` +
  `target_duration_unit` (`DAYS`|`MONTHS`, 1 month = 30 days) and
  converts to canonical `target_duration_days` before the service
  layer; both-or-neither enforced, >365 days rejected. Read side
  exposes `target_duration_days` on `Goal`, `Roadmap` and the admin/
  mentor `RoadmapSummarySerializer`.
- **AI roadmap**: prompt `roadmap-v4` states the exact duration and
  per-sprint day windows; sprint count = `ceil(days/7)` with a shorter
  final sprint. `validate_roadmap_payload` takes a required
  `target_duration_days` (callers pass `goal.target_duration_days` at
  generate and approve time) and derives sprint count, day bounds,
  per-sprint task min/max and workload caps from it. Task `day` is
  bounded by the goal duration and normalized into the sprint window.
- **Draft PATCH** (`RoadmapDraftSerializer`) validates sprint count and
  day windows against the goal's duration via serializer context, so
  user edits follow the same layout rules as generated drafts.
- Caveat: editing a goal's duration after a draft exists makes the
  stored draft fail re-validation at approve time — the user regenerates.

## 2026-12-04 — Outdated roadmap detection + safe regeneration (Option A)

- **`Roadmap.goal_snapshot`** (JSONField): the 7 goal settings
  (title, description, level, daily minutes, target_duration_days,
  session slot, language) captured at generation time. Migration 0005
  backfills existing roadmaps with the goal's *current* config — the
  best available approximation; unknowable pre-feature edits are not
  detectable.
- **`Roadmap.is_outdated`**: snapshot vs current goal config. Exposed
  on `RoadmapSerializer` and `RoadmapSummarySerializer`.
- **`RoadmapStatus.SUPERSEDED`**: approving a replacement draft marks
  the goal's previous APPROVED roadmap SUPERSEDED inside the same
  transaction as materialization — old sprints/tasks/progress are
  preserved as history and simply stop appearing on the board (board
  reads only APPROVED). One APPROVED per goal still holds.
- **`GET /roadmaps/me/` now prefers DRAFT over APPROVED** so a pending
  regeneration is previewable/approvable while the old plan stays
  active underneath.
- **New `POST /roadmaps/{id}/discard/`** deletes only DRAFT roadmaps
  (204), making "abandon draft" a real path back to the approved plan.
- Regeneration is always user-initiated; nothing auto-regenerates on
  goal edit.

## Roadmap generation performance fix (2026-12-04)

- **Model pinned to `granite4.1:3b`** in `.env` (was unset → code default
  drifted to `llama3.2:3b` in the dev server's environment). Smoke tests
  on this CPU-only host: `gemma3:1b` failed schema validation on every
  attempt (too weak for depends_on/task-count rules); `gemma3:4b` and
  `llama3.2:3b` exceed the 600s request timeout; `granite4.1:3b` produced
  a valid 5-sprint/30-day roadmap in ~371s on the first attempt.
- **Roadmap-only generation budget**: `num_ctx` 16384→8192,
  `num_predict` 6144→4096, `temperature` 0.4→0.1, passed per-call from
  `ai/services.py` (`ROADMAP_NUM_CTX`, `ROADMAP_NUM_PREDICT`,
  `ROADMAP_TEMPERATURE`). `ollama_generate` keeps the old values as
  defaults for any future AI feature. 2048 tokens proved too small —
  it truncated the JSON mid-structure.
- **Prompt `roadmap-v5`**: clarifies `depends_on` indexes must be
  smaller than the task's own position, and states the per-sprint
  minimum task count explicitly. `MAX_ATTEMPTS=2` unchanged — retries
  already happen only on recoverable validation failures.

## Dedicated /roadmap page (2026-12-04)

- New authenticated route `/roadmap` (USER role) renders the APPROVED
  roadmap: goal summary (title + target duration) + materialized
  sprints/tasks via the existing `ApprovedSprintCard`.
- `GET /api/v1/roadmaps/me/?status=approved` — additive query param on
  the existing endpoint returning the APPROVED roadmap even when a
  DRAFT exists (the default `me/` behaviour still prefers DRAFT for
  the review flow). Unknown status values → 400. New selector
  `approved_roadmap_for_user`; frontend `fetchApprovedRoadmap` +
  `useApprovedRoadmap` (`["roadmap","approved"]` key, invalidated on
  approve). No new endpoints.
- `/goal` "View roadmap" now links to `/roadmap`; "Review draft" still
  goes to `/dashboard` where the approve/discard UI lives. A pending
  draft shows an amber notice on `/roadmap` linking back to review.

## Learner-owned task workflow (2026-12-04)

- **Statuses are now TODO / IN_PROGRESS / DONE** — `REVIEW` removed from
  `RoadmapTaskStatus`. Allowed transitions: TODO→IN_PROGRESS,
  IN_PROGRESS→TODO|DONE, DONE→IN_PROGRESS (reopen). Task completion
  never depends on scrum-master approval; the mentor is an
  accountability partner only.
- **Migration `goals.0006_task_status_workflow`**: converts existing
  REVIEW tasks to IN_PROGRESS (all other data untouched) + AlterField
  for the reduced choices. Applied to dev DB; no REVIEW rows remain.
- **Removed endpoints**: `POST /tasks/{id}/approve/` and
  `/request-changes/` deleted (404). `board.services.approve_task` /
  `request_changes` and `selectors.task_for_reviewer` removed.
- **Mentor read-only surfaces**: `GET /mentor/review-tasks/` →
  `GET /mentor/active-tasks/` returning IN_PROGRESS tasks of currently
  assigned learners only. User detail `review_tasks` → `active_tasks`;
  summary `pending_review_count` → `in_progress_count`. Serializer
  `TaskReviewReadSerializer` → `MentorTaskReadSerializer`.
- **Frontend**: board has 3 columns; detail sheet offers only legal
  moves (incl. reopen from DONE); optimistic updates unchanged. Mentor
  dashboard/detail show in-progress tasks read-only with a link to the
  learner profile; approve/request-changes UI deleted.

## Collaborative task board (2026-12-04)

- **Shared board access**: the task board is now collaborative.
  Learners manage their own board; assigned SCRUM_MASTERs and ADMINs can
  view AND manage boards of learners they may access (active assignment /
  all users). Scoped via `board.selectors.can_access_learner` +
  `tasks_for_actor` / `task_for_actor` / `sprint_for_actor` — out-of-scope
  learners 404 (no existence leak). Reassignment revokes access
  immediately (ended_at check).
- **New endpoints/params**: `POST /api/v1/tasks/` creates a TODO task on
  an APPROVED-roadmap sprint (ownership derived server-side from the
  sprint's roadmap; `order` = next free slot). `GET /api/v1/tasks/?user=<uuid>`
  lists another learner's board for permitted actors. PATCH unchanged in
  shape but now actor-scoped.
- **Audit**: `RoadmapTask.last_modified_by` (nullable FK, SET_NULL,
  migration `goals.0007_task_last_modified_by`). `TaskReadSerializer`
  exposes `owner_id`, `last_modified_by`, `last_modified_by_email`;
  frontend shows a subtle "Last edited by …" note when the modifier is
  not the owner. Ownership never changes on mentor/admin edits.
- **Concurrency**: PATCH remains last-write-wins on editable fields;
  `updated_at` + `last_modified_by` record who changed what last. No
  version/etag locking added (MVP); optimistic UI invalidates on settle.
- **Frontend**: `/board` is now role-aware — USER sees own board;
  SCRUM_MASTER/ADMIN get a learner picker (`?learner=<uuid>`) backed by
  existing assigned-users/admin-users endpoints, then the same 3-column
  board with a "Viewing X's board" header. Detail sheet gained an edit
  form (title, description, minutes, acceptance criteria) plus priority
  and status controls; "New task" sheet creates tasks on any sprint of
  the viewed board. Nav "Board" item now visible to all roles.

## AI-assisted roadmap revision (2026-12-04)

- **New endpoint**: `POST /api/v1/roadmaps/revise/` — body `{feedback}`
  (3–2000 chars), same `ai` throttle scope and error mapping as
  `/generate/`. Scoped to `request.user` like all roadmap endpoints:
  mentors/admins get 404 (no goal of their own to revise); learners can
  never pass another user's id.
- **Flow**: `goals.services.revise_roadmap_for_user` requires an ACTIVE
  goal + APPROVED roadmap, sends the current plan (sprints + per-task
  status) and feedback to Ollama via
  `ai.services.generate_roadmap_revision_payload`, then stores the result
  through the existing `_replace_draft` — a separate DRAFT, approved plan
  untouched. Prompt `roadmap-revise-v1` instructs minimal-change revision
  within the same sprint/duration/budget contract; validation is the
  shared `validate_roadmap_payload` (same schema, retries, scaling).
- **Approval path unchanged**: learner approves the draft via the existing
  `/roadmaps/{id}/approve/` — atomic supersede keeps the old roadmap,
  sprints and tasks (incl. DONE progress) as SUPERSEDED history; the
  board reads only APPROVED so old/new tasks never mix. Discard deletes
  only the DRAFT.
- **Frontend**: `/roadmap` page gains "Improve with AI" (feedback form →
  generating state → inline draft preview via the shared
  `RoadmapContent` with approve/discard); the approved plan stays visible
  below under "Currently approved plan" until the draft is approved.

## Scrum Master accountability dashboard (2026-12-04)

- **Scope**: `/mentor` dashboard now shows headline counts (assigned
  learners, today's reports submitted/pending, blockers, needs-attention)
  plus a filterable per-learner accountability list backed by real
  CheckIn/RoadmapTask data. New endpoints:
  `GET /api/v1/mentor/dashboard/`, enriched
  `GET /api/v1/mentor/assigned-users/?filter=all|reported|pending|blockers|attention`,
  `GET|POST /api/v1/mentor/users/{id}/followups/`,
  `GET /api/v1/admin/followups/`.
- **"Today"** is `timezone.localdate()` (configured TIME_ZONE), matching
  `checkins.services.today_for`. No per-user cadence field exists yet, so
  "pending" means no check-in dated today.
- **Needs-attention rules** are deterministic constants in
  `apps/mentoring/accountability.py` (`RECENT_CHECKIN_STALE_DAYS=3`,
  `STALE_TASK_PROGRESS_DAYS=7`). Reasons are machine-readable strings:
  `missed_today_report`, `reported_blockers`, `no_recent_checkin`,
  `no_recent_task_progress` (only when the learner has open tasks on an
  approved roadmap — task `updated_at` is the progress signal). No AI
  scoring, per spec.
- **FollowUpNote** (mentoring app): private per-author notes on a learner.
  Mentors only ever read/write their own notes for actively assigned
  learners; reassignment revokes access via the assignment scope, and
  notes are never shared between scrum masters. Admins read all via the
  admin endpoint. No notifications/chat added (out of scope).

## Learner dashboard (2026-12-04)

- `/dashboard` (USER) now renders card sections: current goal, learning
  progress, what-to-work-on, daily check-in status, scrum master, recent
  activity — all from existing endpoints (`/goals/me/`, `/roadmaps/me/?status=approved`,
  `/tasks/`, `/checkins/today/`, `/checkins/`, `/auth/me/`). The check-in
  form (`CheckinSection`) and roadmap workflow (`RoadmapSection`) remain
  below the cards; the pending-report CTA anchors to `#daily-report`.
- **Task model has no calendar dates** (only roadmap-relative `day`), so
  no "tasks due today" are invented — the focus card shows real
  IN_PROGRESS tasks plus the next TODO items, with a link to `/board`.
- **Progress counts** are computed client-side from `/api/v1/tasks/`,
  which only returns tasks on the APPROVED roadmap (SUPERSEDED/DRAFT
  excluded — covered by test).
- **Mentor brief**: `UserSerializer` (`/auth/me/`, login, signup) gained a
  read-only `mentor` field `{id, name, email, assigned_at}` from the
  user's ACTIVE assignment; `null` when unassigned/ended. Private
  FollowUpNote data is never exposed to learners.
- "Recent activity" merges own check-ins (`created_at`) and board task
  `updated_at` timestamps; omitted-empty state when no data.

## Public landing page (2026-12-04)

- `/` is now the public marketing landing page for anonymous visitors.
  Previously it redirected everyone: session -> `/dashboard`, no session ->
  `/login`. The session redirect is preserved — logged-in users still land
  on `/dashboard`; only anonymous visitors see the landing page. The
  edge `proxy.ts` matcher was NOT extended (no auth needed for `/`), and
  `/login` + `/signup` remain the auth entry points.
- All landing copy lives in `messages.landing` (en.ts) per the i18n rule;
  the footer copyright year is a tiny client component because Cache
  Components forbids `new Date()` during prerender.
- Product visuals are static, token-based mocks (dashboard card + kanban
  columns) — no fabricated analytics, testimonials or user data.

## Task board drag-and-drop upgrade (2026-12-04)

- Added `@dnd-kit/sortable` + `@dnd-kit/utilities` — official companion
  packages of the existing `@dnd-kit/core` (same DnD system, not a second
  one). Needed for smooth sibling reordering, insertion animation and
  sortable keyboard coordinates.
- Within-column order is NOT persisted (`order` is server-owned), so
  sortable gives live reorder visuals during drag; only status changes
  hit the API, exactly as before. Same-column drops are visual no-ops.
- Column highlight is driven by `onDragOver` + drop-target resolution
  (not `useDroppable.isOver`, which stays false when the pointer is over
  a card because `closestCorners` picks the card as collision).
- Keyboard: Space lifts/drops, arrows move (sortableKeyboardCoordinates),
  Enter opens the detail sheet — Enter removed from dnd-kit start codes
  to avoid conflict.
- Click-after-drag suppression via timestamp (drag end -> click fires on
  the same card); previously a drag could open the detail sheet.

## Task board drag-and-drop visual polish (2026-12-04)

- **Preview ordering during drag**: `onDragOver` now maintains a
  `previewColumnItems` map (active card removed from its column and
  inserted at the resolved drop index) rendered through the existing
  `SortableContext`s. Previously cross-column drags left an invisible
  layout hole in the source column and gave no insertion affordance in
  the destination until the optimistic PATCH landed. The preview is
  cleared on drag end/cancel, and on mutation settle for committed moves
  (rollback on API failure restores both status and position).
- **Drop slot**: the in-list dragged card renders as a dashed
  `border-primary/60` placeholder with a "Drop here" label instead of
  `opacity: 0`, so the insertion point is visible inside the stack.
- **Lift**: `DragOverlay` card gets `shadow-xl`, `ring-1` and a
  `motion-safe:scale-[1.03]` lift; `dropAnimation` is 220ms and collapses
  to 0 under `prefers-reduced-motion` (matched once via
  `matchMedia`). Column drop target keeps the ring highlight; empty
  columns show the "Drop tasks here" affordance.
- **Drag guard**: pointer-down on interactive descendants (buttons, links,
  inputs, menu items) is stopped before reaching dnd-kit listeners so
  card actions can't accidentally start a drag. The card root itself is
  `role="button"`, so the guard compares against `currentTarget`.
- No new dependencies; still `@dnd-kit/core` + `sortable` + `utilities`.
  Same-column drops remain visual no-ops (server owns `order`); status
  transitions still go through `useUpdateTask` optimistic update +
  rollback, deduped by `pendingRef`.

## Multi-page public website (2026-12-04)

- Public marketing routes live in a new `(public)` route group with a
  shared `layout.tsx` (header + footer). The landing page moved from
  `app/page.tsx` to `app/(public)/page.tsx` — same `/` URL, still
  redirects logged-in users to `/dashboard` via the session cookie.
- New static routes: `/features`, `/how-it-works`, `/faq`, `/about`,
  `/contact`, `/terms`, `/privacy`. Auth routes (`/login`, `/signup`)
  and the `(app)` authenticated shell are untouched; `proxy.ts` needed
  no changes (public paths were never protected).
- Shared marketing UI extracted to `components/landing/public-ui.tsx`
  (`PageHero`, `SectionHeading`, `CtaBand`) and
  `components/landing/legal-doc.tsx`; header/footer are
  `public-header.tsx` / `public-footer.tsx`. The old single-page
  `landing-nav.tsx` was removed.
- Landing page slimmed to hero+CTA, problem, feature/how/FAQ previews
  (each linking to its full page) and a final CTA; the separate board
  mock section was dropped as redundant with the hero visual.
- All copy lives in `messages.landing.pages` (en.ts) — no hard-coded
  user-facing strings. FAQ expanded to 8 items shared by the landing
  preview (first 4) and the `/faq` page (all).
- Terms & Privacy are clearly-marked DRAFTS with `[bracketed]`
  placeholders for legal entity name, effective date, support/privacy
  contact and liability terms — owner/legal review required before
  publication. No company registration details, addresses or
  compliance claims were invented. The contact page deliberately has
  no invented support email; it routes learners/mentors to sign-in and
  notes a support address will be published before launch.

## Design system & app shell unification (2026-12-05)

- New semantic tokens in `globals.css`: `--warning` (amber-700 light /
  amber-400 dark) and `--destructive-foreground`; radius scale completed
  (`sm`/`xl`/`2xl` derived from `--radius`) so cards, board cards and
  controls share one radius family. Overlay keyframes (`ap-fade-*`,
  `ap-slide-*`) added because `animate-in`/`slide-in-from-*` utilities
  referenced by Sheet/DropdownMenu had no animation plugin — replaced
  with arbitrary `animate-[...]` utilities (no new dependency).
- New shared primitives: `ui/badge.tsx` (default/secondary/outline/
  success/warning/destructive), `components/page-header.tsx`,
  `components/feedback.tsx` (`EmptyState`, `ErrorState`, `ErrorStateBody`).
  All status pills and load-error blocks now go through these; hardcoded
  `emerald-*`/`amber-*` Tailwind palette classes were removed.
- `AppShell` now has a branded sidebar (Route mark + app name linking to
  the role's home), role-filtered nav with prefix active-state matching
  (nested routes like `/mentor/users/[id]` highlight correctly), a USER
  "Roadmap" nav item (was missing), and a footer with avatar initials,
  email and a role `Badge`. Mobile keeps the top bar + Sheet nav; sheet
  close label is i18n'd (`common.close`).
- Native `<select>` elements aligned to the Input surface (border-input,
  shadow-sm, ring focus). Grids that only defined responsive columns got
  explicit `grid-cols-1` — implicit `auto` tracks were causing horizontal
  overflow on mobile (fixed a real 499px overflow on `/dashboard`).
- `Noto Sans Devanagari` loaded via `next/font/google` and added to
  `--font-sans` (was referenced but never loaded). Role labels centralized
  in `lib/roles.ts` (`roles.*` messages); profile menu shows "User /
  Scrum master / Admin" instead of raw enum values.
- Verified: USER/SCRUM_MASTER/ADMIN at 1280px and 390px — no horizontal
  overflow, role-correct nav, dark theme via `prefers-color-scheme`.
  Pre-existing issue noted: `GET /api/v1/{mentor,admin}/followups/`
  returns 500 on this dev DB (backend, unrelated to UI).

## 2026-12-05 — Manual Roadmap Builder (from scratch)

- **New endpoint** `POST/PUT /api/v1/roadmaps/manual/` (`ManualRoadmapView`):
  POST creates an empty manual DRAFT seeded with the goal's fixed weekly
  sprint layout (`ceil(target_duration_days/7)` sprints, `ai_model`/
  `prompt_version` left blank as the manual marker); 409
  `roadmap_draft_exists` when a draft already exists — the client offers
  resume/discard instead of silently overwriting. PUT replaces the
  caller's draft with **relaxed** structural validation
  (`ManualDraftSerializer`) so a partially built plan saves at any point.
- **Approval remains the strict gate**: `approve_roadmap` re-validates via
  `ai_services.validate_roadmap_payload` unchanged — exact sprint count,
  1+ tasks per sprint (3–8 per full week), day windows, non-empty
  acceptance criteria, workload caps. Manual drafts therefore cannot
  add/remove sprints: the sprint count is derived from the goal's
  `target_duration_days`, so the builder edits the fixed weekly phases
  (title/description) rather than offering add/delete. Same for task
  `depends_on` (always `[]`) and `order` (array index).
- **Scoped to `request.user`** like every roadmap endpoint — a
  SCRUM_MASTER/ADMIN can only ever create/edit their own draft, never a
  learner's (verified by tests).
- **Frontend**: "Edit manually" on `/roadmap` opens a chooser —
  "Start from scratch" (creates the manual draft, 409 → resume/discard
  dialog) and "Edit approved roadmap" (disabled, coming soon). The
  builder lives at `/roadmap/new`: inline sprint/task editing, task
  reorder (up/down) and move-between-sprints, debounced whole-draft PUT
  autosave, preview dialog with pre-approval warnings, explicit approve
  (flushes pending save first) and discard. New `ui/dialog.tsx` centered
  modal primitive + `ap-dialog-*` keyframes.
- Dashboard still hosts no roadmap content; draft review happens on
  `/roadmap` (goal page "Review draft" link updated accordingly).

## Task attributes: importance / difficulty / goal task defaults

- `RoadmapTask.priority` (LOW/MEDIUM/HIGH) was **renamed** to
  `importance` with new choices LOW/NORMAL/HIGH/CRITICAL (migration 0008:
  RenameField + data migration MEDIUM→NORMAL + AlterField). A separate
  `difficulty` field (EASY/MEDIUM/HARD) was added. Both default safely
  for existing rows (NORMAL/MEDIUM).
- `Goal` gained optional planning prefs `default_task_minutes` (5–240,
  default 30) and `default_task_difficulty` (default MEDIUM). They seed
  the manual builder, the board create sheet, board task creation
  (server-side fallback) and AI generation/revision prompts + validator
  defaults — never a goal-wide importance.
- AI draft schema marks importance/difficulty optional; the validator
  coerces missing/invalid values to safe defaults (NORMAL + goal
  difficulty) rather than rejecting the roadmap. Prompt versions bumped
  to roadmap-v6 / roadmap-revise-v2.
- Board cards encode meaning in text badges + surface tint (importance)
  and border weight (difficulty) — never colour alone; the same chrome
  helpers (`components/board/task-attributes.ts`) drive the dashboard
  next-task card.
- The manual builder no longer edits sprint titles/descriptions: sprint
  labels are derived as "Week N" from order at save time (the stored
  draft still carries the title the approval contract requires).

## Roadmap approval task-count rules + board sprint picker

- Approval validation no longer enforces per-week task counts: a sprint
  may contain zero or any reasonable number of tasks. The only count
  rule is roadmap-wide — at least one valid task total
  (`validate_roadmap_payload`). Per-task field validation (title,
  minutes, day, acceptance criteria, depends_on) is unchanged. The
  strict draft serializer also allows empty task lists so learners can
  save incomplete weeks while editing. AI prompts still *suggest* 3–5
  tasks/week as generation guidance — that is prompt text, not a
  validation gate.
- New `GET /api/v1/tasks/sprints/` returns the visible APPROVED
  roadmap's sprints (same `?user=` scoping as the task list) so the
  Add Task drawer lists every week — including empty ones — instead of
  inferring options from existing tasks.

## Dynamic board columns + task modal redesign

- **`BoardColumn` model** (`apps.board`) owns the learner's Kanban
  workflow: `owner` (User), `name`, `color` (token enum, not hex),
  `position`, `is_done`. Unique (owner, name); partial unique constraint
  allows at most one `is_done` column per owner. Columns belong to the
  learner, not a roadmap — one board spans all approved roadmaps.
- **`RoadmapTask.column`** is a PROTECT FK (non-null). The legacy
  `status` field is kept as a *derived* summary: done column -> DONE,
  first column -> TODO, anything between -> IN_PROGRESS. All existing
  consumers (mentor accountability, streaks, AI prompts, dashboards)
  keep working unchanged. Writes now go through `column`; PATCHing the
  old `status` field returns 400 `field_not_writable`.
- **Status re-derivation** happens on every column move and after
  structural column changes (reorder/delete-of-first) via
  `sync_task_statuses`. Column reorder therefore can flip a task's
  derived TODO/IN_PROGRESS — that is intended: position defines stage.
- **Column guards**: names unique per owner case-insensitively (service
  check + DB constraint), empty names rejected, the done column and the
  last remaining column cannot be deleted, non-empty columns cannot be
  deleted (service check + PROTECT).
- **New columns insert before the done column** so Done stays last by
  default. `position` PATCH takes a target index; positions are
  renormalized to 0..n-1.
- **Endpoints**: `GET/POST /api/v1/board-columns/`,
  `PATCH/DELETE /api/v1/board-columns/{id}/` — same `?user=<uuid>`
  scoping as tasks (learner self, assigned scrum master, admin; else
  404). GET provisions default To Do/In Progress/Done lazily.
- **Data migration** (`goals.0009` + `0010`): nullable FK + backfill
  (default columns per task owner, status->column mapping) in one
  migration, `SET NOT NULL` in a second — a single migration mixing DML
  and the NOT NULL alter hits Postgres "pending trigger events" on the
  deferred FK.
- **Frontend**: board columns are fully data-driven (dnd-kit droppable =
  column UUID). Add/Edit Task and Task Detail are centered `Dialog`
  modals (max-h-85vh, internal scroll), replacing the full-height
  `Sheet` drawer. Add Task auto-selects the first sprint; learners with
  no APPROVED roadmap get a clear empty state linking to /roadmap
  instead of a dead dropdown. Mobile keeps the single-column tab
  pattern; desktop uses a horizontally scrollable column flex row.

## In-app notifications + smart reminders (phase 1)

- **New `apps.notifications` app.** `Notification` (recipient, type,
  title, message, link, read_at, dedupe_key) and
  `NotificationPreference` (one per user, lazily created; reminder_days
  JSON list of ISO weekdays, reminder_time, reminder_timezone, three
  category flags, paused). In-app only — no email/push channels.
- **Privacy**: notification APIs have no `?user=` scoping at all — every
  endpoint is hard-scoped to `request.user`. Mentors/admins cannot read a
  learner's notification history (verified by tests).
- **Idempotency**: `dedupe_key` + partial unique constraint
  (recipient, dedupe_key) makes event hooks and repeated command runs
  safe. Event notifications fire via `transaction.on_commit` inside the
  existing services (`approve_roadmap`, `create_followup`,
  `create_task`/`update_task` for non-owner actors only).
- **Reminder engine** lives in `apps/notifications/reminders.py`
  (`evaluate_user`), separate from the `send_reminders` management
  command so eligibility is unit-testable. Gated on the learner's local
  weekday + preferred time in their configured timezone; per-category
  cooldowns (task 2d, inactivity 7d) plus per-day dedupe keys.
- **Scheduling**: `manage.py send_reminders` is cron-safe (hourly is
  plenty — learners only receive reminders after their local preferred
  time on selected weekdays). No Celery/Redis added.
- **Follow-up notes stay private**: the learner gets a generic "your pace
  partner left a note" notification; note content is never included.
- **Task events are deliberately narrow**: only task creation by a
  non-owner and moves into the done column notify — routine edits and
  learner self-moves stay silent.
