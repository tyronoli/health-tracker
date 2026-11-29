from datetime import datetime, timedelta

from django.db.models import Model, QuerySet

from apps.accounts.models import NotificationSettings, User
from apps.appointments.models import Appointment
from apps.core.timeutils import owner_zone
from apps.medications import refills
from apps.medications.models import Medication
from apps.medications.scheduling import DueDose

from . import push, services
from .models import AppointmentReminder, DoseReminder, LowSupplyAlert

# Same pattern as the email functions in services.py: a marker row per thing sent, claimed
# with an atomic update, released if sending fails. Push uses its own `push_sent_at` column,
# so email and push never block each other.


def _push_owners() -> QuerySet[User]:
    return User.objects.filter(is_active=True, push_subscriptions__isnull=False)


def _claim(model: type[Model], now: datetime, **identity) -> Model | None:
    """Take the right to push this item. Only one caller can win, even across workers."""
    row, _ = model._default_manager.get_or_create(**identity)
    won = model._default_manager.filter(pk=row.pk, push_sent_at__isnull=True).update(
        push_sent_at=now
    )
    return row if won else None


def _release(model: type[Model], rows: list[Model]) -> None:
    model._default_manager.filter(pk__in=[r.pk for r in rows]).update(push_sent_at=None)


# ---------- doses ----------


def _dose_message(owner: User, doses: list[DueDose]) -> tuple[str, str]:
    tz = owner_zone(owner)
    lines = []
    for dose in doses:
        medication = dose.schedule.medication
        name = services._one_line(f"{medication.name} {medication.dosage}")
        pills = services._pills(dose.schedule.pills_per_dose)
        time_text = dose.scheduled_for.astimezone(tz).strftime("%H:%M")
        lines.append(f"{name}: {pills} at {time_text}")
    if len(doses) == 1:
        title = f"Time to take {services._one_line(doses[0].schedule.medication.name)}"
    else:
        title = f"Time to take {len(doses)} medications"
    return title, "\n".join(lines)


def send_dose_push(now: datetime) -> int:
    """Push everyone whose dose time has just passed. Returns how many people were notified."""
    owners = (
        _push_owners()
        .filter(medications__active=True, medications__schedules__active=True)
        .distinct()
    )
    sent = 0
    for owner in owners:
        if not NotificationSettings.for_user(owner).push_enabled:
            continue
        claimed = [
            (due, _claim(DoseReminder, now, schedule=due.schedule, scheduled_for=due.scheduled_for))
            for due in services.due_for_reminder(owner, now)
        ]
        won = [(due, row) for due, row in claimed if row is not None]
        if not won:
            continue

        title, body = _dose_message(owner, [due for due, _ in won])
        ttl = int(services.CATCH_UP.total_seconds())  # a late dose reminder is noise
        if push.send_to_user(owner, title, body, url="/", ttl=ttl) == 0:
            _release(DoseReminder, [row for _, row in won])
            continue
        sent += 1
    return sent


# ---------- appointments ----------


def _appointment_message(owner: User, appointments: list[Appointment]) -> tuple[str, str, str]:
    tz = owner_zone(owner)
    if len(appointments) == 1:
        a = appointments[0]
        when = a.starts_at.astimezone(tz).strftime("%A %d %b, %H:%M")
        parts = [when, services._one_line(a.provider_name), services._one_line(a.location)]
        title = f"Upcoming appointment: {services._one_line(a.title)}"
        return title, " · ".join(p for p in parts if p), f"/appointments/{a.pk}"

    lines = [
        f"{services._one_line(a.title)}: {a.starts_at.astimezone(tz).strftime('%A %d %b, %H:%M')}"
        for a in appointments
    ]
    return f"{len(appointments)} appointments coming up", "\n".join(lines), "/appointments"


def send_appointment_push(now: datetime) -> int:
    """Push owners about appointments starting soon. Goes to the owner's devices only."""
    owners = (
        _push_owners()
        .filter(appointments__status=Appointment.Status.SCHEDULED, appointments__starts_at__gt=now)
        .distinct()
    )
    sent = 0
    for owner in owners:
        prefs = NotificationSettings.for_user(owner)
        if not prefs.push_enabled:
            continue
        lead = timedelta(minutes=prefs.appointment_reminder_minutes)
        due = services.due_appointments(owner, now, lead, channel="push_sent_at")
        claimed = [
            (a, _claim(AppointmentReminder, now, appointment=a, starts_at=a.starts_at)) for a in due
        ]
        won = [(a, row) for a, row in claimed if row is not None]
        if not won:
            continue

        title, body, url = _appointment_message(owner, [a for a, _ in won])
        if push.send_to_user(owner, title, body, url=url) == 0:
            _release(AppointmentReminder, [row for _, row in won])
            continue
        sent += 1
    return sent


# ---------- low supply ----------


def _low_supply_message(medications: list[Medication], now: datetime) -> tuple[str, str]:
    lines = []
    for m in medications:
        name = services._one_line(f"{m.name} {m.dosage}")
        line = f"{name}: {services._pills(m.pills_remaining)} left"
        days = refills.days_supply_left(m, now)
        if days == 0:
            line += " (less than a day of supply)"
        elif days is not None:
            line += f" (about {days} {'day' if days == 1 else 'days'})"
        lines.append(line)
    if len(medications) == 1:
        title = f"{services._one_line(medications[0].name)} is running low"
    else:
        title = f"{len(medications)} medications are running low"
    return title, "\n".join(lines)


def send_low_supply_push(now: datetime) -> int:
    """Push owners once per downward crossing of a refill threshold."""
    medications = list(
        Medication.objects.filter(
            active=True,
            owner__is_active=True,
            owner__push_subscriptions__isnull=False,
            low_supply_alert_raised_at__isnull=False,
        )
        .select_related("owner")
        .prefetch_related("schedules")
        .distinct()
    )
    if not medications:
        return 0

    already = set(
        LowSupplyAlert.objects.filter(
            medication__in=medications, push_sent_at__isnull=False
        ).values_list("medication_id", "raised_at")
    )
    by_owner: dict[int, list[Medication]] = {}
    for m in medications:
        if (m.pk, m.low_supply_alert_raised_at) not in already:
            by_owner.setdefault(m.owner_id, []).append(m)

    sent = 0
    for owned in by_owner.values():
        owner = owned[0].owner
        if not NotificationSettings.for_user(owner).push_enabled:
            continue
        claimed = [
            (m, _claim(LowSupplyAlert, now, medication=m, raised_at=m.low_supply_alert_raised_at))
            for m in owned
        ]
        won = [(m, row) for m, row in claimed if row is not None]
        if not won:
            continue

        title, body = _low_supply_message([m for m, _ in won], now)
        if push.send_to_user(owner, title, body, url="/medications", ttl=86400) == 0:
            _release(LowSupplyAlert, [row for _, row in won])
            continue
        sent += 1
    return sent
