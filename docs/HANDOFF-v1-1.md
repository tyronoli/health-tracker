# Health Tracker: handoff after V1-8

## How we work
- Read docs/CONTEXT.md first and follow it. One task at a time from TASK.md: tests first, then code, then tick the box.
- Before coding: tell me which files you still need to see. Don't assume files that weren't attached. If you can't read my GitHub repo from the chat, ask me to attach the file.
- When you give code: full file path above every code block, code inline, NO downloadable files or artifacts.
- I can't run code in the chat. After each step, list the exact commands: backend (from backend/, venv active): `pytest`, `ruff format .`, `ruff check .`, `mypy .`; frontend (from frontend/): `npm test`, `npm run lint`, `npm run typecheck`, `npm run build`. I paste failures back.
- Fake data only. One branch per piece, merged by pull request. I am a junior developer: explain new concepts briefly.

## Stack
Django 5.2 + DRF (session auth + CSRF), PostgreSQL and Redis in Docker, Celery + django-celery-beat, React + TypeScript + Vite + Tailwind v4 + TanStack Query v5 + React Router. Developed on Ubuntu.

## State
V1-0 to V1-8 are done: medications, schedules, doses, refills, appointments, care links, email and web push reminders, rate limits, JSON errors, production settings, password change and reset, data export (JSON and Excel), account deletion, seed_demo, OpenAPI command, authorization audit, docs and README.

Not done: the v1.0 release checklist (all checks green, scan git history for secrets, tag v1.0), `GET /api/health/`, real SMTP email, deployment.

## Decisions for the next work (V1.1)
- Finish and tag v1.0 first, with no new features, then build V1.1.
- Deployment is parked and will be done after the features (V1.2).
- Voice recordings were DROPPED (Philippine all-party consent rule). Not part of V1.1.
- Caregivers see new data view-only. Each care link gets per-category switches (medications and doses, appointments, lab results, measurements). Existing links keep what they have; NEW categories start OFF. The permission helper enforces it, and a hidden category returns the same denial as no access. Modelled on Apple Health sharing.
- "Download by owner only" is enforced for the download endpoint and button; a viewer can still see the file, so it can't prevent screenshots.
- Medicine image: one per medicine, upload or camera (`capture`), shrink in the browser, click to view, image in the push notification (web push `image` option; iPhone may not show it; setting to turn it off). Not in emails.
- Measurements: blood pressure (systolic, diastolic), blood sugar (with timing: fasting, before meal, after meal, bedtime, random), weight. mg/dL and kg. Generic `kind` so more types can be added later.
- Labels are computed when displayed, never stored, neutral wording, always attributed ("per AHA guideline, ask your doctor"). BP uses AHA categories; a single reading is labelled "this reading", never a diagnosis; severe range says to retake and contact a clinician. Blood sugar defaults to non-diabetes ranges, with an optional personal target range from the person's doctor. Weight shows change over 7 days. The app gives no medical advice.
- Graphs: 7 days default, 30 days, custom date range. Report = a print-friendly page saved as PDF from the browser.
- Lab results: image or PDF attached, viewable in the app.
- Navigation: tabs Home, Health, History, Profile. Top bar: app name left, bell and settings icons right. The bell shows pending care requests and low-supply medications with a count badge. Log out moves out of the navbar (Settings > Account). Settings sections: Profile, Notifications, Appearance, Data, Account. Profile screen edits display name and timezone. Email change stays blocked. Google login (OAuth) is deferred until after deployment.
- Every new model must be added to accounts/export.py (JSON and Excel) and to account deletion, and links to User with CASCADE. Files on disk are NOT deleted by database cascades, so file cleanup must be built in the storage foundation.

## Plan, in order
1. v1.0 release checklist and tag
2. R1: navigation and Settings refactor, editable profile
3. V1.1-1: file storage foundation (upload model, size and type limits, per-person access checks, file cleanup, export and delete tests). Suggest 50 MB audio no longer needed; images and PDFs only, with per-person quota
4. V1.1-2: per-link sharing categories
5. V1.1-3: medicine image
6. V1.1-4: measurements logging
7. V1.1-5: graphs, labels, print report
8. V1.1-6: lab results with attachments
9. V1.1-7: image in push notifications
10. V1.1-8: measurement reminders (optional)
11. V1.2: deployment (nginx, HTTPS, real SMTP, backups, persistent file storage, health check)

## Known notes
- In dev, emails print in the Celery worker terminal. Restart the worker after pulling new tasks.
- `ruff format` once reformatted older files; review diffs before committing.
- pyproject.toml must have a single `[[tool.mypy.overrides]]` block (a duplicate key broke ruff and mypy once).
- Please re-attach: docs/CONTEXT.md, TASK.md, docs/API.md, README.md (my copies may be stale), plus the files each piece needs.