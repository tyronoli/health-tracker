"""Create FAKE demo users and data, so the app can be tried without typing everything in.

    python manage.py seed_demo            # create (does nothing if the demo users exist)
    python manage.py seed_demo --reset    # delete the demo users, then create them again

Only the demo accounts (demo.*@example.com) are ever touched. The password is public, so
this refuses to run when DEBUG is off unless you pass --force.
"""

from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts.models import User
from apps.appointments.models import Appointment
from apps.care.models import CareLink
from apps.medications import scheduling
from apps.medications.models import DoseLog, Medication, Schedule

DEMO_PASSWORD = "Demo-Passw0rd-fake"
DEMO_EMAILS = [
    "demo.alex@example.com",
    "demo.mum@example.com",
    "demo.dad@example.com",
]
HISTORY_DAYS = 7

# name, email, timezone
USERS = {
    "alex": ("Alex (demo)", DEMO_EMAILS[0], "Asia/Manila"),
    "mum": ("Mum (demo)", DEMO_EMAILS[1], "Europe/London"),
    "dad": ("Dad (demo)", DEMO_EMAILS[2], "Asia/Manila"),
}

# user -> medications:
# (name, dosage, instructions, pills, threshold, [(hour, minute, pills per dose)])
MEDICATIONS: dict[str, list[tuple[str, str, str, int, int, list[tuple[int, int, int]]]]] = {
    "alex": [
        ("Metformin", "500 mg", "Take with food", 30, 10, [(8, 0, 1), (20, 0, 1)]),
        ("Vitamin D", "1000 IU", "", 60, 10, [(8, 0, 1)]),
        ("Atorvastatin", "20 mg", "", 6, 10, [(21, 0, 1)]),  # low on supply
    ],
    "mum": [("Amlodipine", "5 mg", "", 40, 10, [(8, 0, 1)])],
    "dad": [("Losartan", "50 mg", "", 25, 10, [(9, 0, 1)])],
}

# user -> appointments:
# (title, type, days from today (negative = past), hour, minute, status, preparation)
APPOINTMENTS: dict[str, list[tuple[str, str, int, int, int, str, str]]] = {
    "alex": [
        ("Check-up", "checkup", 3, 9, 30, "scheduled", ""),
        ("Chest X-ray", "imaging", 10, 14, 0, "scheduled", "Wear loose clothing"),
        ("Dentist", "checkup", -20, 11, 0, "completed", ""),
        ("Eye test", "checkup", -5, 15, 0, "cancelled", ""),
    ],
    "mum": [("Cardiology consultation", "consultation", 5, 10, 0, "scheduled", "")],
    "dad": [("Blood test", "lab_test", 2, 7, 30, "scheduled", "No food for 8 hours")],
}


def _utc(day: date, at: time, tz: ZoneInfo) -> datetime:
    return datetime.combine(day, at, tzinfo=tz).astimezone(UTC)


class Command(BaseCommand):
    help = "Create fake demo users and data (demo.*@example.com). Safe to repeat."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--reset", action="store_true", help="Delete the demo users first, then recreate them."
        )
        parser.add_argument(
            "--force", action="store_true", help="Allow running when DEBUG is off (not advised)."
        )

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG and not options["force"]:
            raise CommandError(
                "Refusing to create accounts with a public password while DEBUG is off. "
                "Use --force only if you are sure."
            )

        with transaction.atomic():
            existing = User.objects.filter(email__in=DEMO_EMAILS)
            if existing.exists():
                if not options["reset"]:
                    self.stdout.write(
                        "The demo users already exist, nothing changed. "
                        "Use --reset to delete and recreate them."
                    )
                    return
                existing.delete()  # the database cascades to everything they own
            self._create()

        self.stdout.write(self.style.SUCCESS("Demo data created. Log in with:"))
        for _, email, _tz in USERS.values():
            self.stdout.write(f"  {email}")
        self.stdout.write(f"Password for all of them: {DEMO_PASSWORD}")

    def _create(self) -> None:
        now = scheduling.current_time()
        users = {
            key: User.objects.create_user(
                email=email, password=DEMO_PASSWORD, display_name=name, timezone=tz
            )
            for key, (name, email, tz) in USERS.items()
        }

        # alex can edit mum's profile and only view dad's; dad has asked to see alex's.
        CareLink.objects.create(
            caregiver=users["alex"], recipient=users["mum"], status="active", permission="edit"
        )
        CareLink.objects.create(
            caregiver=users["alex"], recipient=users["dad"], status="active", permission="view"
        )
        CareLink.objects.create(
            caregiver=users["dad"], recipient=users["alex"], status="pending", permission="view"
        )

        for key, user in users.items():
            self._medications(key, user, now)
            self._appointments(key, user, now)

    def _medications(self, key: str, user: User, now: datetime) -> None:
        tz = ZoneInfo(user.timezone)
        today = now.astimezone(tz).date()
        for name, dosage, instructions, pills, threshold, times in MEDICATIONS[key]:
            medication = Medication.objects.create(
                owner=user,
                name=name,
                dosage=dosage,
                instructions=instructions,
                pills_remaining=pills,
                refill_threshold=threshold,
            )
            for hour, minute, per_dose in times:
                schedule = Schedule.objects.create(
                    medication=medication,
                    time_of_day=time(hour, minute),
                    days_of_week=[0, 1, 2, 3, 4, 5, 6],
                    start_date=today - timedelta(days=14),
                    pills_per_dose=per_dose,
                    tracking_started_at=now - timedelta(days=14),
                )
                self._history(schedule, today, tz)

    def _history(self, schedule: Schedule, today: date, tz: ZoneInfo) -> None:
        """A week of past doses: mostly taken, some skipped, some missed (always the same)."""
        for offset in range(1, HISTORY_DAYS + 1):
            when = scheduling.scheduled_instant(schedule, today - timedelta(days=offset), tz)
            pattern = (offset + schedule.pk) % 10
            status = "missed" if pattern == 0 else "skipped" if pattern == 1 else "taken"
            DoseLog.objects.create(
                medication=schedule.medication,
                schedule=schedule,
                scheduled_for=when,
                status=status,
                logged_at=when + timedelta(minutes=3),
                pills_used=schedule.pills_per_dose if status == "taken" else 0,
            )

    def _appointments(self, key: str, user: User, now: datetime) -> None:
        tz = ZoneInfo(user.timezone)
        today = now.astimezone(tz).date()
        for title, kind, days, hour, minute, status, preparation in APPOINTMENTS[key]:
            Appointment.objects.create(
                owner=user,
                title=title,
                type=kind,
                starts_at=_utc(today + timedelta(days=days), time(hour, minute), tz),
                status=status,
                preparation=preparation,
            )
