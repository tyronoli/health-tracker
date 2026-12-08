health-tracker/
├── README.md                      # how to run, test, reset
├── TASK.md                        # roadmap
├── docker-compose.yml             # db (Postgres), redis
├── .env.example                   # variable names only, no secrets
├── .gitignore
├── scripts/
│   ├── context.sh                 # builds the context file for a new chat
│   └── generate_vapid_keys.py     # web push keys
│
├── docs/
│   ├── PRD.md  SRS.md  API.md  architecture.md  CONTEXT.md
│
├── backend/
│   ├── manage.py
│   ├── requirements.txt  requirements-dev.txt
│   ├── pyproject.toml             # ruff, mypy, pytest settings
│   ├── conftest.py                # shared fixtures (users, clients, clears throttle cache)
│   │
│   ├── config/
│   │   ├── settings.py            # everything environment-specific comes from .env
│   │   ├── urls.py                # each app's urls under /api/, JSON 404 catch-all LAST
│   │   ├── asgi.py  wsgi.py
│   │   └── celery.py
│   │
│   └── apps/
│       ├── core/                  # shared helpers, no models
│       │   ├── exceptions.py      #   the one error format, 429 message
│       │   ├── throttling.py      #   rate limits (login, register, invite, reset, export...)
│       │   ├── pagination.py  timeutils.py  authentication.py  views.py (JSON 404/500)
│       │   ├── testing.py         #   caregiver permission-matrix helpers
│       │   ├── management/commands/seed_demo.py   # FAKE demo data
│       │   └── tests/             #   audit_table.py, endpoint inventory, authorization
│       │                          #   audit, throttling, production settings, schema, seed
│       ├── accounts/              # User, NotificationSettings
│       │   ├── views.py  serializers.py  urls.py
│       │   ├── emails.py  tasks.py          #   password reset mail, sent by Celery
│       │   └── export.py  export_xlsx.py    #   download my data (JSON and Excel)
│       ├── care/                  # CareLink, invites
│       │   ├── permissions.py     #   can_access_profile(): the one authorization gate
│       │   ├── services.py        #   state changes, row-locked
│       │   └── emails.py          #   invitation mail
│       ├── medications/           # Medication, Schedule, DoseLog
│       │   ├── scheduling.py  doses.py  refills.py
│       │   └── management/commands/mark_missed_doses.py
│       ├── appointments/          # Appointment
│       │   └── services.py
│       ├── reminders/             # one marker row per thing sent
│       │   ├── models.py          #   DoseReminder, AppointmentReminder, LowSupplyAlert,
│       │   │                      #   PushSubscription
│       │   ├── services.py        #   email reminders and alerts
│       │   ├── push.py            #   pywebpush sender
│       │   ├── push_services.py   #   push reminders and alerts
│       │   ├── tasks.py           #   Celery jobs (beat schedule in settings.py)
│       │   └── views.py           #   /api/push/ endpoints
│       └── assistant/             # V2 (planned)
│           ├── models.py          #   Conversation, Message
│           ├── llm.py             #   the only file that talks to a model
│           ├── tools.py           #   the four read-only tools
│           ├── agent.py           #   tool-calling loop
│           ├── prompts.py         #   system prompt
│           └── evals/             #   question set + runner
│
└── frontend/                      # React + Vite + TypeScript + Tailwind PWA
    ├── package.json  vite.config.ts  tsconfig.json  index.html
    ├── public/                    # manifest.webmanifest, icons, sw.js (push only, no caching)
    └── src/
        ├── main.tsx  App.tsx      # routes (public pages sit outside RequireAuth)
        ├── api/                   # client.ts (CSRF, errors, blob downloads) + one file per resource
        ├── context/               # AuthProvider, ProfileProvider (profile switcher)
        ├── hooks/                 # TanStack Query hooks, push device, install prompt
        ├── pages/                 # Login, Register, ForgotPassword, ResetPassword, Today,
        │                          # Medications, MedicationDetail, History, Appointments,
        │                          # Care, Settings, Appearance
        ├── components/            # shared UI (Button, Card, MedicalNotice, ...)
        ├── lib/                   # date/time formatting, push helpers
        ├── theme/                 # modes, accents, contrast test
        └── test/                  # mockApi, fixtures, renderPage