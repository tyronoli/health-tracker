import logging
from datetime import datetime, timedelta

from django.conf import settings
from django.core.mail import send_mail

from apps.accounts.models import NotificationSettings, User
from apps.appointments.models import Appointment
from apps.core.timeutils import owner_zone
from apps.medications import refills, scheduling
from apps.medications.models import DoseLog, Medication
from apps.medications.scheduling import DueDose

from .models import AppointmentReminder, DoseReminder, LowSupplyAlert

logger = logging.getLogger(__name__)

# A reminder is still worth sending this long after the dose time. After that it is noise.
CATCH_UP = timedelta(minutes=30)

FOOTER = "This is a reminder from your Health Tracker. It is not medical advice.\n"


def _one_line(text: str) -> str:
    """Collapse whitespace so user text is safe in an email subject (no newlines)."""
    return " ".join(text.split())


def _pills(count: int) -> str:
    return f"{count} {'pill' if count == 1 else 'pills'}"


def _deliver(owner: User, subject: str, body: str) -> bool:
    """Send one email. A failure is logged with the user id only, never the content."""
    try:
        send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [owner.email], fail_silently=False)
    except Exception:
        logger.exception("Could not send a reminder email to user %s", owner.pk)
        return False
    return True


# ---------- dose reminders (V1-7a) ----------


def due_for_reminder(owner: User, now: datetime) -> list[DueDose]:
    """Doses whose time has just passed, that nobody has logged yet."""
    today = scheduling.local_today(owner, now)
    candidates: list[DueDose] = []
    for day in (today - timedelta(days=1), today):  # yesterday too, for a dose just before midnight
        for due in scheduling.due_doses_for_date(owner, day):
            recent = now - CATCH_UP < due.scheduled_for <= now
            if recent and due.scheduled_for >= due.schedule.tracking_started_at:
                candidates.append(due)
    if not candidates:
        return []

    logged = set(
        DoseLog.objects.filter(
            schedule__in=[c.schedule for c in candidates],
            scheduled_for__in=[c.scheduled_for for c in candidates],
        ).values_list("schedule_id", "scheduled_for")
    )
    return [c for c in candidates if (c.schedule.pk, c.scheduled_for) not in logged]


def _claim(due: DueDose, now: datetime) -> DoseReminder | None:
    """Take the right to send this reminder. Only one caller can win, even across workers."""
    reminder, _ = DoseReminder.objects.get_or_create(
        schedule=due.schedule, scheduled_for=due.scheduled_for
    )
    won = DoseReminder.objects.filter(pk=reminder.pk, email_sent_at__isnull=True).update(
        email_sent_at=now
    )
    return reminder if won else None


def _release(reminders: list[DoseReminder]) -> None:
    DoseReminder.objects.filter(pk__in=[r.pk for r in reminders]).update(email_sent_at=None)


def _compose(owner: User, doses: list[DueDose]) -> tuple[str, str]:
    tz = scheduling.owner_zone(owner)
    lines = []
    for dose in doses:
        medication = dose.schedule.medication
        name = f"{medication.name} {medication.dosage}".strip()
        pills = dose.schedule.pills_per_dose
        time_text = dose.scheduled_for.astimezone(tz).strftime("%H:%M")
        lines.append(f"- {name}: {pills} {'pill' if pills == 1 else 'pills'} at {time_text}")

    if len(doses) == 1:
        subject = f"Time to take {doses[0].schedule.medication.name}"
    else:
        subject = f"Time to take {len(doses)} medications"

    body = (
        f"Hi {owner.display_name or 'there'},\n\n"
        "It's time for:\n" + "\n".join(lines) + f"\n\nLog it here: {settings.SITE_URL}/\n\n"
        "This is a reminder from your Health Tracker. It is not medical advice.\n"
    )
    return subject, body


def send_dose_reminders(now: datetime) -> int:
    """Email everyone whose dose time has just passed. Returns how many emails were sent."""
    owners = User.objects.filter(
        is_active=True, medications__active=True, medications__schedules__active=True
    ).distinct()

    sent = 0
    for owner in owners:
        if not NotificationSettings.for_user(owner).email_enabled or not owner.email:
            continue

        claimed = [(due, _claim(due, now)) for due in due_for_reminder(owner, now)]
        won = [(due, reminder) for due, reminder in claimed if reminder is not None]
        if not won:
            continue

        subject, body = _compose(owner, [due for due, _ in won])
        try:
            send_mail(
                subject, body, settings.DEFAULT_FROM_EMAIL, [owner.email], fail_silently=False
            )
        except Exception:
            # Give the claims back so the next run can try again. Log ids only, never content.
            logger.exception("Could not send a dose reminder email to user %s", owner.pk)
            _release([reminder for _, reminder in won])
            continue
        sent += 1
    return sent


# ---------- appointment reminders (V1-7b) ----------


def due_appointments(
    owner: User, now: datetime, lead: timedelta, channel: str = "email_sent_at"
) -> list[Appointment]:
    """Scheduled appointments that start within `lead` from now and have not been reminded.

    `channel` is the marker column to check: "email_sent_at" or "push_sent_at".
    An appointment created inside the lead window is included straight away, as long as
    it has not started. "Not reminded" is judged per start time, so a moved appointment
    is due again.
    """
    candidates = list(
        Appointment.objects.filter(
            owner=owner,
            status=Appointment.Status.SCHEDULED,
            starts_at__gt=now,
            starts_at__lte=now + lead,
        ).order_by("starts_at", "id")
    )
    if not candidates:
        return []

    already = set(
        AppointmentReminder.objects.filter(
            appointment__in=candidates, **{f"{channel}__isnull": False}
        ).values_list("appointment_id", "starts_at")
    )
    return [a for a in candidates if (a.pk, a.starts_at) not in already]


def _claim_appointment(appointment: Appointment, now: datetime) -> AppointmentReminder | None:
    reminder, _ = AppointmentReminder.objects.get_or_create(
        appointment=appointment, starts_at=appointment.starts_at
    )
    won = AppointmentReminder.objects.filter(pk=reminder.pk, email_sent_at__isnull=True).update(
        email_sent_at=now
    )
    return reminder if won else None


def _release_appointments(reminders: list[AppointmentReminder]) -> None:
    AppointmentReminder.objects.filter(pk__in=[r.pk for r in reminders]).update(email_sent_at=None)


def _compose_appointments(owner: User, appointments: list[Appointment]) -> tuple[str, str]:
    tz = owner_zone(owner)
    blocks = []
    for a in appointments:
        when = a.starts_at.astimezone(tz).strftime("%A %d %b, %H:%M")
        lines = [f"- {_one_line(a.title)}: {when}"]
        if a.provider_name:
            lines.append(f"  Provider: {_one_line(a.provider_name)}")
        if a.location:
            lines.append(f"  Where: {_one_line(a.location)}")
        if a.preparation:
            # Shown exactly as the user wrote it. The app never adds its own advice.
            lines.append(f"  Preparation (from your clinic): {_one_line(a.preparation)}")
        blocks.append("\n".join(lines))

    if len(appointments) == 1:
        subject = f"Upcoming appointment: {_one_line(appointments[0].title)}"
    else:
        subject = f"{len(appointments)} appointments coming up"

    body = (
        f"Hi {owner.display_name or 'there'},\n\n"
        "You have coming up:\n"
        + "\n".join(blocks)
        + f"\n\nDetails: {settings.SITE_URL}/appointments\n\n"
        + FOOTER
    )
    return subject, body


def send_appointment_reminders(now: datetime) -> int:
    """Email owners about appointments starting soon. Returns how many emails were sent.

    Goes to the appointment's owner only, never to a caregiver (NOTIF-7).
    """
    owners = User.objects.filter(
        is_active=True,
        appointments__status=Appointment.Status.SCHEDULED,
        appointments__starts_at__gt=now,
    ).distinct()

    sent = 0
    for owner in owners:
        prefs = NotificationSettings.for_user(owner)
        if not prefs.email_enabled or not owner.email:
            continue

        lead = timedelta(minutes=prefs.appointment_reminder_minutes)
        claimed = [(a, _claim_appointment(a, now)) for a in due_appointments(owner, now, lead)]
        won = [(a, r) for a, r in claimed if r is not None]
        if not won:
            continue

        subject, body = _compose_appointments(owner, [a for a, _ in won])
        if not _deliver(owner, subject, body):
            _release_appointments([r for _, r in won])  # the next run tries again
            continue
        sent += 1
    return sent


# ---------- low-supply alerts (V1-7b) ----------


def _claim_alert(medication: Medication, now: datetime) -> LowSupplyAlert | None:
    raised_at = medication.low_supply_alert_raised_at
    if raised_at is None:
        return None

    alert, _ = LowSupplyAlert.objects.get_or_create(
        medication=medication,
        raised_at=raised_at,
    )
    won = LowSupplyAlert.objects.filter(
        pk=alert.pk,
        email_sent_at__isnull=True,
    ).update(email_sent_at=now)

    return alert if won else None


def _release_alerts(alerts: list[LowSupplyAlert]) -> None:
    LowSupplyAlert.objects.filter(pk__in=[a.pk for a in alerts]).update(email_sent_at=None)


def _compose_low_supply(
    owner: User, medications: list[Medication], now: datetime
) -> tuple[str, str]:
    lines = []
    for m in medications:
        name = _one_line(f"{m.name} {m.dosage}")
        line = f"- {name}: {_pills(m.pills_remaining)} left"
        days = refills.days_supply_left(m, now)
        if days == 0:
            line += " (less than a day of supply)"
        elif days is not None:
            line += f" (about {days} {'day' if days == 1 else 'days'})"
        lines.append(line)

    if len(medications) == 1:
        subject = f"{_one_line(medications[0].name)} is running low"
    else:
        subject = f"{len(medications)} medications are running low"

    body = (
        f"Hi {owner.display_name or 'there'},\n\n"
        "These medications are running low:\n"
        + "\n".join(lines)
        + f"\n\nAfter a refill, record it here: {settings.SITE_URL}/medications\n\n"
        + FOOTER
    )
    return subject, body


def send_low_supply_alerts(now: datetime) -> int:
    """Email owners once per downward crossing of a refill threshold.

    A medication is a candidate while its marker is set and no email has been sent for
    that exact `raised_at`. Refilling clears the marker; the next crossing sets a new
    one, which is a new candidate.
    """
    medications = list(
        Medication.objects.filter(
            active=True, owner__is_active=True, low_supply_alert_raised_at__isnull=False
        )
        .select_related("owner")
        .prefetch_related("schedules")
    )
    if not medications:
        return 0

    already = set(
        LowSupplyAlert.objects.filter(
            medication__in=medications, email_sent_at__isnull=False
        ).values_list("medication_id", "raised_at")
    )
    by_owner: dict[int, list[Medication]] = {}
    for m in medications:
        if (m.pk, m.low_supply_alert_raised_at) not in already:
            by_owner.setdefault(m.owner_id, []).append(m)

    sent = 0
    for owned in by_owner.values():
        owner = owned[0].owner
        if not NotificationSettings.for_user(owner).email_enabled or not owner.email:
            continue

        claimed = [(m, _claim_alert(m, now)) for m in owned]
        won = [(m, alert) for m, alert in claimed if alert is not None]
        if not won:
            continue

        subject, body = _compose_low_supply(owner, [m for m, _ in won], now)
        if not _deliver(owner, subject, body):
            _release_alerts([alert for _, alert in won])
            continue
        sent += 1
    return sent
