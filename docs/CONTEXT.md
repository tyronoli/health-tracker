# CONTEXT.md: how this project works (read this first)

This file is for whoever helps build the project next: a new chat, a new tool, or you in six months.
It describes **how the code is organised and the rules it follows**. It does not say what is finished.
Progress lives in `TASK.md`. Requirements are in `docs/PRD.md` and `docs/SRS.md`. Endpoints are in `docs/API.md`.

**Update this file whenever a new rule or pattern is introduced.** Keep it short and specific.

## What this is
A personal health tracker: medications, doses, refills, appointments, reminders. A caregiver can have their own
login and, with consent, view (or edit) a family member's profile. It is a **practice project: fake data only**, and
it is a **tracker, not medical advice** (the app must never give dosing or medical advice).

## Stack
- Backend: Python 3.12, Django 5.2, Django REST Framework, PostgreSQL (Docker), Celery + Redis + django-celery-beat.
  Session authentication with CSRF (no JWT). JSON only.
- Frontend: React + TypeScript + Vite, Tailwind CSS v4, TanStack Query v5, React Router (declarative mode, `react-router`).
- Tests: pytest, pytest-django, ruff, mypy (backend); Vitest, Testing Library, ESLint, `tsc` (frontend).
- Dev machine: Ubuntu (one machine runs it through WSL). One `.env` in the repo root, never committed.

## Layout
```
backend/config/            settings, urls, celery.py
backend/apps/core/         shared: exceptions, pagination, timeutils, testing helpers
backend/apps/accounts/     User (email login, timezone), NotificationSettings, auth endpoints
backend/apps/care/         CareLink (caregiver -> recipient), permission helpers, profiles endpoint
backend/apps/medications/  Medication, Schedule, DoseLog; scheduling.py, doses.py, refills.py
backend/apps/appointments/ Appointment
backend/apps/reminders/    DoseReminder, AppointmentReminder, LowSupplyAlert, PushSubscription; services.py (email), push.py + push_services.py (web push), tasks.py (Celery)
backend/apps/uploads/   Upload (private files), validation.py (magic bytes), storage.py, services.py
frontend/src/{api,components,context,hooks,lib,pages,theme,test}
```

## Backend rules
1. **Business logic goes in service modules** (`services.py`, `scheduling.py`, `doses.py`, `refills.py`), not in views or serializers.
2. **Authorization goes through `apps/care/permissions.py` only.** Never write your own check.
   - `can_access_profile(user, target, write=False)`: owner always; a caregiver only through an `active` CareLink; `edit` needed for writes. One-directional.
   - `get_target_profile(user, profile_id, write=False)`: for `?profile=` and a `profile` body field. No access (or unknown id) gives 403, a malformed id gives 400.
   - `check_object_access(user, owner, write=False)`: for a single object. Not visible at all gives 404, visible but read-only gives 403.
3. **Viewsets override `get_object()`**: missing and forbidden objects return the *same* `NotFound()`, so existence never leaks. `get_queryset()` is only for list endpoints. `create()` checks access *before* validating the body. The owner of a new object comes from the profile, never from a request field.
4. **Every endpoint has tests** proving another user is denied. Data endpoints use the caregiver matrix in `apps/core/testing.py` (`prepare`, `matrix`): six link states (no link, pending, declined, revoked, active view, active edit) against each action, with the expected status codes.
5. **New endpoint** Add a row to `apps/core/tests/audit_table.py` and to `CASES` in `test_authorization_audit.py`. `test_endpoint_inventory.py` fails if a real route is missing from the table.
6. **Errors have one shape**: `{"error": {"code", "message", "fields"?}}` (`apps/core/exceptions.py`). Anonymous requests get 401. Conflicts use the `Conflict` exception (409) with a code such as `already_logged`. Unknown `/api/` URLs get a JSON 404 from the catch-all `api_not_found`, and crashes get a JSON 500 from `handler500` (`apps/core/views.py`). The catch-all must stay the LAST entry in `config/urls.py`, and the 500 message never contains exception text.
7. **Pagination**: `DefaultPagination` (page_size 20, `page_size` up to 100). Small nested lists are plain arrays.
8. **Times**: store UTC; each user has an IANA `timezone`. Use `apps/core/timeutils.py` (`owner_zone`, `local_midnight`, `parse_date_param`). Date filters (`from`, `to`) are inclusive local dates in the **data owner's** timezone, not the caller's. API datetimes must carry an offset (naive ones are rejected).
9. **Tests freeze time through a seam**: `scheduling.current_time()` (medications, reminders) and `appointments.services.current_time()`. Always call them as `module.current_time()` so monkeypatching works.
10. **Fixtures** (in `backend/conftest.py`): `make_user`, `alex` (caregiver), `mum` (recipient), `stranger`, `make_link`, `client_for(user)`, `make_medication`, `make_schedule`, `make_dose_log`. App-specific ones live in each app's `tests/conftest.py`.
11. Check before every commit: `pytest`, `ruff format .`, `ruff check .`, `mypy .` (from `backend/`).
12. **Rate limits** live in `apps/core/throttling.py` and are attached per view (`throttle_classes`, or `get_throttles` for one viewset action). Rates are in `settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]`. Counters are in Django's cache; `conftest.py` clears it before every test. Behind a reverse proxy set `NUM_PROXIES` (default 0 ignores `X-Forwarded-For`, so it cannot be forged), and set `USE_REDIS_CACHE=true` when running more than one web worker. A new sensitive endpoint (password reset, change password) gets its own throttle class and a test.
13. **Two requests can change the same row at once.** Any state change that depends on the current state (care links, refills) does: `with transaction.atomic():`, re-read the row with `select_for_update()`, check the state on that fresh copy, then save. See `care/services.py` (`_lock`) and `medications/refills.py`. Test it with a stale copy (change the row behind the copy's back, then call the service) and a `FOR UPDATE` check on the captured SQL.
14. **Settings come from the environment** (`config/settings.py`, names in `.env.example`). `DJANGO_DEBUG` is off unless exactly true/1/yes. With debug off: secure cookies, HTTPS redirect, HSTS, and a refusal to start with a short or `change-me` secret key. Hosts and CSRF origins are comma-separated variables. `DJANGO_BEHIND_PROXY=true` (trust `X-Forwarded-Proto`) and `NUM_PROXIES=1` go together, and only behind a proxy that overwrites those headers. The CSRF cookie must stay readable by JavaScript. A new setting that changes with the environment gets a test in `test_production_settings.py`.
15. **Every model that stores a user's data must be added to `accounts/export.py`** (data export) and to account deletion. The export contains only the user's own rows, no secrets (password hash, push endpoints and keys), and other people only by display name and to account deletion. Deletion relies on the database cascading from User, so every model with a user's data must link to User with on_delete=CASCADE. test_every_relation_to_user_cascades enforces it. Uploads appear in the export as metadata only, never file bytes.
16. **Demo data** comes from `python manage.py seed_demo` (`apps/core/management/commands/seed_demo.py`): users `demo.*@example.com`, public password, refuses to run unless `DEBUG` is on (or `--force`), `--reset` deletes only the demo users. When you add a model with user data, add some to the seed too. `seed_demo` creates no uploads, because they need real files.
17. **OpenAPI schema** is generated on demand: `python manage.py spectacular --file /tmp/openapi.yaml`. It is not served over HTTP and not committed. `test_openapi_schema.py` fails if an endpoint in `audit_table.py` is missing from it. Warnings about "unable to guess serializer" are expected for plain `APIView`s.
18. **Files.** Uploaded files are never served from a public folder. They are streamed by an endpoint that checks `can_access_profile` and the care link's category switch. Download is owner-only. Database cascades do not delete files on disk, so deleting a record, account or upload must also delete its file. Validate the real content type and size. Uploads are validated by their first bytes, stored under a random name with the extension of the detected type, and written after their database row. Limits come from `UPLOAD_MAX_BYTES` and `UPLOAD_QUOTA_BYTES`. Upload views go through readable_upload in `uploads/views.py`; any new access rule (such as the category switch) goes there. File views use `IgnoreClientContentNegotiation`, so images load in <img> tags. Files are served with the detected content type, nosniff and no-store.
Upload views go through readable_upload in `uploads/views.py`; any new access rule (such as the category switch) goes there. File views use `IgnoreClientContentNegotiation`, so images load in <img> tags. Files are served with the detected content type, nosniff and no-store. A `post_delete` signal (uploads/signals.py) removes the file after the transaction commits. It covers single deletes and account deletion. Never delete an upload with raw SQL or _raw_delete, because that skips the signal.
19. **Sharing categories.** A care link grants access per category (medications and doses, appointments, lab results, measurements). New categories start OFF for existing links. Check the category in `care/permissions.py`, never in views.
20. **Health labels.** Labels such as "normal range" are computed when shown, never stored, always name their source, and never state a diagnosis. The app gives no medical advice.

## Domain rules worth knowing
- **Doses are calculated, not stored.** `scheduling.due_doses_for_date(owner, local_date)` derives them from `Schedule` rows (`time_of_day` is the owner's local wall-clock time; weekdays Monday=0). A `DoseLog` row exists only once a dose is taken, skipped, or marked missed. Unique per (schedule, scheduled_for).
- `Schedule.tracking_started_at`: doses before it are never auto-marked missed. It resets when timing changes.
- Missed doses: `doses.mark_missed_doses` runs every 5 minutes (Celery). The grace period is per user (`NotificationSettings.missed_dose_grace_minutes`, default 60). Editing or deleting a schedule first records what was missed under the old rules.
- Refills: taking a dose deducts `pills_per_dose` (never below 0) and stores `pills_used` on the log; undoing returns exactly that. `Medication.low_supply_alert_raised_at` is set on a downward crossing of the threshold and cleared when back above (`refills.next_alert_state`).
- Medications are soft-deleted (`active=false`). Appointments are really deleted; "cancelled" is a status.
- Reminders: `DoseReminder` (unique per dose) records that an email was sent. Sending first claims the row with an atomic update, so two workers never both send. Failures release the claim. Logs contain user ids only, never emails or medication names.
- Reminders and alerts: one marker row per thing sent (`DoseReminder`, `AppointmentReminder`, `LowSupplyAlert`). Email and push each have their own column (`email_sent_at`, `push_sent_at`), so they are claimed and retried independently, and a push-only or email-only user works. Sending first claims the row with an atomic update, so two workers never both send. Failures release the claim. Logs contain user ids only, never emails, endpoints, keys or medication names.
- Web push: `push.send_to_user` sends to every device of one user and deletes subscriptions the push service reports gone (404 or 410). It does not check the on/off switch: `push_services` does. Subscription keys are secrets and are never returned by the API or shown in the admin. Tests never use the developer's real VAPID keys (an autouse fixture blanks them); use the `push_outbox` fixture to turn push on with a fake sender.
- `public/sw.js` is push-only and caches nothing, so the app never shows stale doses.

## Frontend rules
1. All HTTP goes through `src/api/client.ts` (`api()`): CSRF header, JSON, and errors as `ApiError` (`status`, `code`, `message`, `fields`). Use `fieldError(error, 'name')` to show field errors under inputs.
2. Server data uses TanStack Query hooks (`src/hooks`). After a change, invalidate the affected query keys (`['medications']`, `['today']`, `['doses']`, `['appointments']`, `['care-links']`, `['profiles']`).
3. **Whose data**: `useProfiles()` gives `selected`, `canWrite`, `canWriteTo(ownerId)`. View-only profiles must show no write controls. Times are shown and typed in the **viewed person's** timezone (`selected.timezone`), never the browser's.
4. **Styling uses design tokens only** (`bg-paper`, `text-ink`, `bg-accent`, `border-line`, status colours `taken|missed|low|skipped|info`), defined as CSS variables in `src/index.css`. No raw colours in components. Dark mode and accents only change the variables. `src/theme/contrast.test.ts` checks WCAG contrast for every mode and accent.
5. Shared components: `Button`, `Card`, `StatusTag`, `TextField`, `SelectField`, `FilterChip`, `QueryError`, `ProfileSwitcher`, `ProfileNote`, `FloatingAddLink`.
6. Test helpers: `src/test/mockApi.ts` (routes keyed like `"GET /api/profiles/"`, including the query string), `renderPage` (all providers), `fixtures.ts`. Fake only `Date` (`vi.useFakeTimers({ toFake: ['Date'] })`). Vitest blanks CSS imports, jsdom has no `matchMedia` (stubbed in `setup.ts`).
7. Check before every commit (from `frontend/`): `npm test`, `npm run lint`, `npm run typecheck`, `npm run build`.
8. **Settings and push**: `/settings` is a menu; each section is its own page under `/settings/...` (notifications, appearance, data, account) built on `SettingsSection`. All of it is personal (no profile switcher). Switches and selects save on change through `useUpdateNotificationSettings`. Browser push goes through `usePushDevice` (state: `unsupported | needs-install | denied | loading | error | off | on`) and the helpers in `src/lib/push.ts`. Ask for notification permission first, inside the tap, before any network call. A device counts as "on" only when the browser's own subscription endpoint is also in `GET /api/push/subscriptions/`. In tests, fake browser push with `vi.stubGlobal('Notification', …)`, `vi.stubGlobal('PushManager', …)` and `Object.defineProperty(navigator, 'serviceWorker', …)`, and remove `serviceWorker` again in `afterEach` (see `NotificationsSettingsPage.test.tsx`). Public pages `(/login, /register, /forgot-password, /reset-password)` sit outside RequireAuth, and the reset link in the email must match the `/reset-password?uid=&token=` route.

Navigation: a top bar (app name, alerts bell, settings icon, profile avatar) and four bottom tabs (Today, Health, History, Care). Health is a hub (`/health`) of boxes with a live status line each: Medications (doses taken today, low-supply count) and Appointments (the next visit). It shows the **viewed** profile's data, with the profile switcher, and reuses the query keys of Today, Medications and Appointments. A new health feature adds a box there only when it is built. Care opens the care circle (`/care`). The avatar opens `/profile` (display name and timezone; the email is read-only); Settings is a menu of pages under `/settings/...`, and Log out is under Settings > Account. The alerts bell (`AlertsBell`, `useAlerts`) is always about the logged-in person (pending care requests plus low-supply medications), never the profile being viewed. After a profile edit, `AuthProvider.updateProfile` refreshes all cached queries, because the timezone changes every time on screen.

## Workflow
- One task at a time from `TASK.md`: write the tests first, make them pass, commit, then tick the box.
- One branch per task (`v1-7b-...`), merged by pull request.
- Update `docs/API.md` and this file when behaviour or conventions change.
- Fake data only. Never commit `.env`, `.venv`, `node_modules`, or real personal data.