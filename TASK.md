# TASK.md: Health Tracker roadmap

**Stack:** Django 5 + Django REST Framework, PostgreSQL (Docker), Celery + Redis, React + Vite PWA. Developed in WSL (Ubuntu).
**Rule:** one task at a time. Write the tests, make them pass, commit, then tick the box.
**Data rule:** fake data only. Never put real medical information in the app while building.

Legend: `[ ]` to do, `[x]` done. Every task ends with a **Done when** line. If you can't tick it, the task isn't finished.

**Suggested order of work:** V1-0 to V1-5 (backend, done), V1-F1 to V1-F4 (frontend), V1-6 then V1-F5, V1-7 then V1-F6, V1-8, V1-9 (optional).
Backend tasks hold only backend items. Each one points to the frontend task (V1-F) that builds its screens.

---

# VERSION 1: core tracker (no AI)

## V1-0. Environment and project setup
- [x] WSL 2 + Ubuntu working; `.wslconfig` memory cap set
- [x] Repo created in `~/health-tracker`, `.gitignore`, `docs/` copied in
- [x] `docker-compose.yml` with Postgres; `docker compose up -d db` works
- [x] Django project `config`, `apps/accounts` with custom `User` (timezone field) created BEFORE first migrate
- [x] Settings read from environment variables; `.env.example` up to date
- [x] pytest + pytest-django, ruff, mypy configured; one passing smoke test
- [x] First commit
- **Done when:** `runserver` shows the welcome page, `migrate` runs cleanly, `pytest`, `ruff check .` and `mypy .` all pass, `.env` is not tracked by git.

## V1-1. Accounts
- [x] Email as the login field (change `USERNAME_FIELD`), unique email
- [x] API: register, login, logout, `me` (get and update timezone)
- [x] Session auth + CSRF working with a test client
- [x] Password validation on register
- [x] Tests: register, wrong password, logout, `me` rejects anonymous users
- UI for this task: see V1-F1
- **Done when:** you can register and log in with `curl` or the browser, and anonymous requests to `me` get 401.

## V1-2. Care links and the permission helper
- [x] `CareLink` model: caregiver, recipient, permission (`view` | `edit`), status (`pending` | `active` | `declined` | `revoked`), database constraints (no self-link, one open link per pair)
- [x] Endpoints: invite by email (same response whether or not the account exists), accept (optionally with lower permission), decline, revoke (either side), change permission (recipient), list with filters
- [x] `GET /api/profiles/` for the profile switcher
- [x] `can_access_profile`, `get_target_profile` and `check_object_access` in one module
- [x] Tests: owner allowed; stranger denied; pending, declined and revoked links denied; `view` link cannot write; access is one-directional
- UI for this task: see V1-F4 (profile switcher in V1-F2)
- **Done when:** the permission tests above all pass. This helper gates every later endpoint, so don't move on until it's solid.

## V1-3. Medications
- [x] `Medication` model: owner, name, dosage, instructions, pills_remaining, refill_threshold, active
- [x] CRUD API with soft delete; reads accept `?profile=<user_id>` and go through the permission helper
- [x] "I refilled" action (`POST /api/medications/{id}/refill/`)
- [x] Tests: caregiver permission matrix (six link states against list, get, create, patch, delete, refill)
- UI for this task: see V1-F3
- **Done when:** user A cannot see or change user B's medications, proven by tests.

## V1-4a. Schedules
- [x] `Schedule` model: medication, time_of_day, days_of_week, start_date, end_date, pills_per_dose, active, tracking_started_at
- [x] Service function: doses due on date D in the owner's timezone (stored in UTC), correct across daylight-saving changes
- [x] Schedule API nested under medications, with permission matrix tests
- UI for this task: see V1-F3 (schedule editor)
- **Done when:** the DST tests pass and every caregiver link state gets the right status code.

## V1-4b. Dose log
- [x] `DoseLog` model (`taken` | `skipped` | `missed`), unique per schedule and time
- [x] Endpoints: today's doses, log a dose, correct a log, history with filters
- [x] Missed-dose job (management command) with a 60-minute grace period; history is frozen before a schedule is edited or deleted
- [x] Tests: timezone edge cases, duplicate logging blocked (409), late dose after missed, caregiver matrix
- UI for this task: see V1-F2 (Today) and V1-F4 (history)
- **Done when:** logging a dose twice is rejected, and Today shows the right pending, missed, taken and skipped doses for the owner's local day.

## V1-5. Refill tracking
- [x] Taking a dose deducts `pills_per_dose` (never below 0); each log remembers `pills_used`
- [x] Undo and corrections return exactly what was deducted; skipped and missed leave the count alone
- [x] `days_supply_left` estimate from the schedules in effect
- [x] Low-supply flag, `GET /api/refills/low-supply/`, and a one-time alert marker (`low_supply_alert_raised_at`) raised on a downward crossing
- [x] Tests: decrement, undo, never negative, atomic with duplicates, threshold crossing
- UI for this task: see V1-F3 (low-supply badge)
- **Done when:** taking doses reduces supply, and the alert marker is raised exactly once per crossing.

---

## V1-F. Frontend (React + Vite + TypeScript + Tailwind PWA)

### V1-F1. Scaffold and authentication
- [x] Node 20+ installed in WSL (via nvm); `frontend/` created with Vite, React, TypeScript, Tailwind
- [x] Dev proxy: `/api` requests go to Django so cookies and CSRF stay same-origin
- [x] API client: JSON, CSRF header, and the standard `{"error": {...}}` shape
- [x] AuthContext: load `me`, register, login, logout
- [x] Pages: Login and Register; protected routes
- [x] Tests (vitest + Testing Library): API client and login form
- **Done when:** you can register, log in, refresh and stay logged in, and log out.

### V1-F2. Today screen and profile switcher
- [x] ProfileContext from `/api/profiles/`, plus a switcher that always shows whose data is on screen
- [x] Today: due doses with Taken and Skip buttons, undo, and handling of 403 and 409
- **Done when:** logging a dose updates the screen, and a view-only caregiver sees no write buttons.

### V1-F3. Medications
- [x] List with low-supply badge and "days left", add/edit form, schedule editor, refill button
- **Done when:** you can set up a medication with schedules entirely from the UI.

### V1-F4. History and care circle
- [x] History with filters (date, medication, status)
- [x] Care circle page: invite, accept, decline, revoke, change permission
- **Done when:** two browser sessions can link, share, and revoke access through the UI.

### V1-F5. Appointments UI (after V1-6)
- [x] Upcoming list, month calendar, add/edit/delete form
- **Done when:** appointments show at the right local time for the viewed profile.

### V1-F6. Settings and notifications UI (after V1-7)
- [x] Notification settings, push permission and subscription flow, PWA install prompt
- **Done when:** you can turn email and push on or off and receive a test notification.

---

## V1-6. Appointments
- [x] `Appointment` model: owner, title, provider_name, location, starts_at (UTC), duration_minutes, notes
- [x] CRUD API through the permission helper (`check_object_access` for single objects)
- [x] List endpoint with `from`/`to` for the calendar and `upcoming=true`
- [x] Tests: caregiver permission matrix, timezone handling, same-404 for missing and forbidden
- UI for this task: see V1-F5
- **Done when:** appointments show at the right local time and caregivers see them only with an active link.

## V1-7a. Reminders
- [x] Add Redis to `docker-compose.yml`
- [x] Celery + django-celery-beat configured; worker and beat run locally
- [x] `NotificationSettings` model and endpoints (email on/off, push on/off, appointment lead time, missed-dose grace period); the grace period becomes per-user instead of the global setting
- [x] Task: find doses due now (per user timezone) and send an email reminder; idempotent via `reminder_sent_at`

## V1-7b. Email alerts: appointments, low supply, invitations
Branch: `v1-7b-email-alerts`. Tests first, then code, then tick.

Follows the V1-7a pattern: a marker row per thing sent, claimed with an atomic
update, claim released if sending fails, logs contain user ids only.
- [x] Task: mark missed doses (`reminders.tasks.mark_missed_doses`, in beat every 5 min). Keep the management command for manual use.
- [x] Model `AppointmentReminder` (appointment, starts_at, email_sent_at), unique per (appointment, starts_at). Recording `starts_at` means a rescheduled appointment gets a fresh reminder automatically.
- [x] `services.send_appointment_reminders(now)`:
  - Due when `starts_at - lead <= now < starts_at`, where `lead` is the owner's `appointment_reminder_minutes`, and `status == scheduled`.
  - An appointment created inside the lead window is still reminded once, as long as it hasn't started.
  - Respects `email_enabled`. Goes to the owner only (NOTIF-7). Never to a caregiver.
  - Email shows the time in the owner's timezone, plus provider, location and the `preparation` text as written by the user. Same "not medical advice" footer.
  - One email per owner per run if several are due.
- [x] Model `LowSupplyAlert` (medication, raised_at, email_sent_at), unique per (medication, raised_at). One row per downward crossing, matching `low_supply_alert_raised_at`.
- [x] `services.send_low_supply_alerts(now)`:
  - Candidates are active medications whose `low_supply_alert_raised_at` is set and has no sent row for that exact `raised_at`.
  - Refilling clears the marker, and a later crossing has a new `raised_at`, so it emails again (one email per crossing).
  - Email says pills left and `refills.days_supply_left` when known. Respects `email_enabled`.
- [x] Email on care-link invitation: sent from `care.services.invite` only when the account exists, after the link is created. The API response stays identical for unknown emails.
  - Failure to send must not break or change the response (log the user id, move on).
  - Respects the recipient's `email_enabled`.
  - Body names the caregiver and requested permission, links to `{SITE_URL}/care`.
- [x] Celery tasks `send_appointment_reminders`, `send_low_supply_alerts`; add to `CELERY_BEAT_SCHEDULE` (60 s and 300 s). Invitation mail is sent directly, not through beat.
- [x] Register the new models in `reminders/admin.py`. Run `makemigrations reminders`.
- [x] Tests (add to `apps/reminders/tests/`, plus one in `care/tests/`):
  - appointment: sent once at the lead time; not before; never after start; not for cancelled or completed; not sent twice across runs; owner's timezone in the body; `email_enabled` off sends nothing and claims nothing; caregiver gets nothing; a failed send is retried; moving `starts_at` triggers a new reminder; custom lead time is respected; created inside the window sends once.
  - low supply: one email per crossing; refill then drop again emails again; inactive medication ignored; cleared marker ignored; failed send retried; only the owner is emailed.
  - invitation: known email sends one mail; unknown email sends none and the response is byte-identical; mail failure still returns 201; `email_enabled` off sends none.
  - `test_every_scheduled_task_really_exists` still passes with the new entries.
- [x] Update `docs/API.md` / `docs/CONTEXT.md` (new models, the "marker row per thing sent" rule, the invitation email behaviour).
- **Done when:** an appointment inside its lead time produces exactly one email, a medication crossing its threshold produces exactly one email until refilled and crossed again, and inviting an existing account sends one email while the API response is unchanged. `pytest`, `ruff format .`, `ruff check .` and `mypy .` all pass.

## V1-7c. Web Push and PWA (after V1-7b)
- [x] Web Push: service worker, VAPID keys, `PushSubscription` model, subscribe endpoint, `pywebpush` sender
- [x] PWA manifest and install flow (iPhone push only works when installed to the home screen)
- [x] Tests: reminder fires once, not twice, around timezone and daylight-saving changes
- UI for this task: see V1-F6
- **Done when:** a dose scheduled 2 minutes from now produces exactly one email and one push notification.

## V1-8. Hardening
Done in small pieces, one branch each: 8a audit, 8b JSON errors, 8c notice, 8d rate limits, 8e care-link locking, 8f production settings, 8g change password, 8h/8i password reset (backend and UI), 8j/8j2 data export (JSON and Excel), 8k account deletion, 8l seed command, 8m OpenAPI, docs and README.
- [x] Authorization audit: every endpoint has a test proving another user gets 403/404
- [x] Rate limiting on login, register, invite, password reset, export, account deletion
- [x] Concurrency: lock rows when care links change state
- [x] Account features: password change, reset by email, data export (JSON and Excel), account deletion
- [x] Production-style settings from the environment
- [x] Consistent JSON errors, including unknown `/api/` routes; no stack traces to users
- [x] Seed command that creates FAKE demo users and data
- [x] Visible "tracker only, not medical advice" notice
- [x] Docs match the code: OpenAPI schema command, `API.md` and `architecture.md` updated
- [x] README: how to run, test, and reset everything
- **Done when:** the audit checklist is complete and a fresh clone runs from the README alone.

## V1 release checklist (do this next)
- [ ] All V1 tasks ticked
- [ ] `pytest`, `ruff`, `mypy`, frontend lint, `tsc`, frontend tests and build all green
- [ ] Fresh-clone check: follow the README on a clean folder
- [ ] No secrets in git history (scan for keys, `.env`, VAPID private key)
- [ ] Tag the commit `v1.0`

---

# VERSION 1.1: new features requested by the family
Decisions are in docs/HANDOFF-v1-1.md. with the same text plus the final sentence: R2 (logo and mascot) is frontend only, so that rule does not apply to it.

## R1. Navigation and Settings refactor
- [x] Top bar: app name left; bell (pending care requests and low-supply medications, with a count) and settings icons right
- [x] Bottom tabs: Today, Health (Medications, Appointments, and later Measurements and Lab results), History, Care (care circle)
- [x] Settings is a menu of pages: Notifications, Appearance, Data, Account (change password, log out, delete account). Profile is added by R1e. Log out is removed from the top bar in R1b
- [x] Profile screen: edit display name and timezone (`PATCH /api/auth/me/`); email stays read-only
- [x] Update `CONTEXT.md` frontend rules, `App.tsx` routes and tests
- **Done when:** every existing screen is reachable, no feature was lost, and Log out is only under Settings > Account.

## R2. Logo and mascot (Pip)
Design source: `Pip_Logo_and_Mascot.html` (logo system and four mascot poses). Do R1 first, because the logo goes in the new top bar. Frontend only: no new endpoints, no models, so no export, deletion or audit changes.

### R2a. Brand decisions (the app name is not chosen yet)
Pip is the mascot's name only. The app keeps the working name "Health Tracker" until a real name is chosen.
- [ ] One place for the name: `src/lib/brand.ts` exports `APP_NAME = 'Health Tracker'`. The top bar, the logo wordmark, page titles, `index.html` `<title>`, `manifest.webmanifest` (`name` and `short_name`) and the auth pages read it, so a rename is one edit plus the manifest and `index.html` lines (those two cannot import TypeScript, so a test checks they match `APP_NAME`)
- [ ] Decide how the logo follows the theme: fixed Pine, or follows the chosen accent (Pine, Indigo, Plum, Slate)
- [ ] Decide which design colours map to existing tokens (logo pine `#0F5B4B` vs `--color-accent` `#0F5C4D`; cream, seafoam and night vs paper, accent-soft and the dark surface); add a new token only where nothing fits. `contrast.test.ts` must cover any new token
- [ ] Record the decisions in `docs/CONTEXT.md`
- **Done when:** the theme and token decisions are written in CONTEXT.md, and `brand.ts` plus its test exist.

### R2b. Logo
- [ ] `Logo` component (`src/components/Logo.tsx`): capsule mark alone, and mark with wordmark; variants for light and dark come from design tokens, not raw colours; accessible name; size prop
- [ ] Wordmark text comes from `APP_NAME` and uses the existing `font-display` (Space Grotesk); no new font files. The design shows "Pip" in the wordmark, but that is the mascot's name, so do not copy it. Long names must still fit the top bar (shrink or truncate, with a test using a long name)
- [ ] Use it in the top bar (from R1) and on the Login, Register, Forgot password and Reset password pages (`AuthCard`)
- [ ] Favicon and PWA icons: SVG favicon, 192 and 512 px PNG icons, a maskable icon, and an Apple touch icon; update `index.html` and `public/manifest.webmanifest` (theme and background colour too); remove the default Vite favicon files
- [ ] Small-size variant (no smile, thicker outline) for the favicon and tab icon, as in the design
- [ ] Tests: logo renders with its accessible name in light and dark mode; the top bar and auth pages show it; the manifest lists the icons and each icon file exists
- **Done when:** the logo shows in the top bar and on the auth pages in light and dark mode, and the installed PWA and browser tab show the new icon.

### R2c. Mascot component
- [ ] `Pip` component (`src/components/Pip.tsx`) with a `pose` prop: `hello`, `taken`, `low`, `sleep`; colours from tokens so dark mode works; decorative by default (`aria-hidden`), with an optional `label` when it carries meaning
- [ ] Pip never shows health opinions: the poses react to app events only, and the wording next to Pip never gives advice, a diagnosis or a judgement about the person's health
- [ ] Respect `prefers-reduced-motion`; no animation is required in this piece
- [ ] Tests: each pose renders; `aria-hidden` unless a label is given; no raw colour values in the component
- [ ] A mark-only version (capsule, no text) for places where the name is too long or unknown: favicon, PWA icons, and the narrow phone top bar
- **Done when:** all four poses render in light and dark mode on a test page or in tests, with no raw colours.

### R2d. Use Pip in the app
- [ ] Hello: first-run welcome and empty states (no medications, no appointments, no history yet). Texts say "Welcome" and describe the screen; they do not use the app name, so a rename does not touch them
- [ ] Taken: a short celebration after a dose is logged as taken on Today, never blocking the buttons
- [ ] Low: a gentle refill hint on the low-supply card or the bell list, in the same neutral wording as today
- [ ] Sleep: dark mode empty state or "No more doses today"
- [ ] A setting to hide Pip (Settings > Appearance), saved on this device like the theme
- [ ] Update the existing tests that look for the current empty-state text, and add tests for each placement and for the hide setting
- **Done when:** each pose appears in its place, the hide setting removes all of them, and no existing screen lost a feature.

### R2e. Docs
- [ ] `CONTEXT.md`: add `Logo` and `Pip` to the shared components (frontend rule 5), and a rule: brand colours come from tokens; Pip is decorative and never gives health opinions. The app name lives in src/lib/brand.ts (APP_NAME). Never type the name in a component or a test string.
- [ ] `architecture.md`: list the new components and the public icon files
- **Done when:** the docs match the code.

## R3. Health hub with live status boxes
- [x] Health page is a grid of boxes with icons: Medications (doses taken today, progress, low-supply tag) and Appointments (next visit), for the viewed profile
- [x] Empty states for a first-time user, and an error in one box does not affect the other
- [ ] Each later feature (Measurements, Lab results) adds its own box when built
- **Done when:** the boxes show the right numbers for the viewed person and update after logging a dose or a refill.

## V1.1-1. File storage foundation
- [ ] Upload model with owner, kind, size, content type; images and PDFs only; size limits and a per-person quota
- [ ] Files served only through an endpoint that checks `can_access_profile`; download endpoint owner-only
- [ ] Validate the real file type, not just the extension; safe file names; no public media URL
- [ ] Delete files from disk when a record, an account, or a link-owner is deleted
- [ ] Browser-side image shrinking helper and camera/file picker component
- [ ] Tests: stranger denied, viewer can view but not download, oversized and wrong type refused, cleanup on delete
- **Done when:** a test file can be uploaded, viewed by an allowed caregiver, and is removed from disk on delete.

## V1.1-2. Per-link sharing categories
- [ ] Category switches on each care link (medications and doses, appointments, lab results, measurements); existing links keep what they have, new categories start OFF
- [ ] Recipient edits them on the Care page; enforced in `care/permissions.py`
- [ ] Tests: the caregiver matrix extended with the category switches
- **Done when:** a hidden category returns the same denial as no access.

## V1.1-3. Medicine image
- [ ] One image per medicine (upload or camera), thumbnail in the list, click to view
- **Done when:** the image shows on the list and detail pages, for allowed viewers only.

## V1.1-4. Measurements: logging
- [ ] Blood pressure, blood sugar (with timing), weight; generic `kind`
- [ ] Add, edit, delete; list; caregiver view-only with the sharing switch
- **Done when:** readings can be logged and listed, and a stranger gets 403/404.

## V1.1-5. Graphs, labels and report
- [ ] Line graph per measurement: 7 days default, 30 days, custom range
- [ ] Neutral labels computed at display time, with the guideline named; optional personal target range; weight change over 7 days
- [ ] Print-friendly report page (saved as PDF from the browser)
- **Done when:** graphs and report match the logged data, and no label states a diagnosis.

## V1.1-6. Lab results
- [ ] Record: type (BP, X-ray, blood test...), date, values and unit, notes, attached image or PDF
- [ ] Viewable in the app; download for the owner only
- **Done when:** a result with an attachment can be created, viewed by an allowed caregiver, and downloaded only by the owner.

## V1.1-7. Image in push notifications
- [ ] Medicine image in the dose push (`image` option); setting to turn it off; email unchanged
- **Done when:** an Android device shows the image, and iPhone still shows the normal notification.

## V1.1-8. Measurement reminders (optional)
- [ ] Reminder times per measurement kind, using the marker-row pattern
- **Done when:** one reminder per scheduled time, never twice.

## V1.2. Deployment
- [ ] Production Docker images, nginx (HTTPS, upload size, same origin), real SMTP email, persistent file storage, backups
- [ ] `GET /api/health/`
- [ ] Optional afterwards: Google sign-in (login only)
- **Done when:** the family can install the PWA from the live URL and receive a reminder email and push.
## Ideas parked for later (not v1)
- As-needed doses with no schedule (logging an extra dose)
- Adherence summary endpoint (`/api/doses/adherence/`)
- Caregiver alert when a dose is missed
- Fewer queries for list endpoints that compute estimates

---

# VERSION 2: AI assistant (chat with an AI agent)

**Prerequisite:** V1 finished, especially V1-2 and V1-8 (permissions). The assistant reads health data, so it must obey the same rules as everything else.
**Scope for v2:** read-only. The assistant looks things up and summarizes. It does not change data and does not give medical or dosing advice.

## V2-0. Decisions before coding
- [ ] Provider: hosted LLM API, local model (Ollama), or both behind one interface
- [ ] Placement: a Django app (`apps/assistant`) first; separate FastAPI service only if you need it later
- [ ] Data policy: what is sent to the model, what is stored, how long
- **Done when:** the three decisions are written down in `docs/architecture.md`.

## V2-1. Conversation storage
- [ ] `Conversation` and `Message` models (owner, role, content, created_at)
- [ ] API: create conversation, list mine, get messages, delete conversation
- [ ] Tests: users can only see their own conversations
- **Done when:** deleting a conversation really removes its messages.

## V2-2. LLM client layer
- [ ] One module (`assistant/llm.py`) that all model calls go through
- [ ] Provider chosen by environment variable; timeouts and error handling
- [ ] Tests with a fake provider so tests never call a real model
- **Done when:** you can switch between providers by changing one setting.

## V2-3. Streaming chat endpoint and UI
- [ ] Endpoint that streams the reply as it is generated (async view or streaming response)
- [ ] Basic chat UI: message list, input box, streaming display, stop button
- [ ] Save user and assistant messages
- **Done when:** text appears token by token in the browser and survives a page refresh.

## V2-4. Tools (read-only)
- [ ] Tool functions: `list_upcoming_appointments`, `get_todays_doses`, `list_low_supply_medications`, `get_dose_history`
- [ ] Each tool takes the logged-in user from the server, never from the model's arguments
- [ ] Each tool goes through `can_access_profile`
- [ ] JSON schemas for the tools; validate arguments before running
- [ ] Tests: a tool can never return another user's data, even if the model asks for it
- **Done when:** the permission tests pass for every tool.

## V2-5. Agent loop
- [ ] Model decides when to call tools; run the tool; feed the result back; repeat
- [ ] Maximum steps per message; timeouts; graceful failure message
- [ ] Truncate large tool results
- [ ] Log each step (tool name, duration, success) without logging sensitive content
- **Done when:** "What appointments do I have this week and are any pills running low?" is answered using two tools.

## V2-6. Safety and behavior
- [ ] System prompt: lookup and summarize only; no diagnosis, no dosing or medication-change advice; suggest asking a doctor or pharmacist
- [ ] Treat stored text (appointment notes, medication instructions) as data, never as instructions to the assistant
- [ ] Refusal and redirect responses for medical-advice questions
- [ ] Visible notice in the chat UI that it is an AI and not medical advice
- **Done when:** your safety test cases in V2-8 all pass.

## V2-7. Privacy and retention
- [ ] Decide and implement: what gets stored, retention period, delete-my-chats button
- [ ] Redact or minimize what is sent to a hosted model; or default to a local model
- [ ] Document the data flow in the README
- **Done when:** you can state exactly what data leaves your machine and when.

## V2-8. Evaluation
- [ ] Build a test set of 30 to 50 questions: normal lookups, tool use, medical-advice traps, other-user data requests, prompt-injection attempts
- [ ] Script that runs the set and reports pass/fail per category
- [ ] Re-run after every prompt, model, or tool change
- **Done when:** you have a baseline pass rate saved, and permission and safety categories are at 100%.

## V2-9. Limits and cost control
- [ ] Per-user rate limit and daily token budget
- [ ] Context-window management for long conversations
- [ ] Clear error messages when limits are hit
- **Done when:** a runaway loop or spammy user cannot run up cost or lock up the server.

## V2-10. Optional extensions
- [ ] Retrieval over appointment notes with pgvector (summarize and search your own notes)
- [ ] Move the assistant into a separate FastAPI service
- [ ] Write actions (e.g. "log my dose") with explicit user confirmation, as a v3 idea

## V2 release checklist
- [ ] All V2 tasks ticked and evals green
- [ ] No endpoint or tool can leak another user's data
- [ ] Tag the commit `v2.0`