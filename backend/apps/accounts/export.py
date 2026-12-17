"""Builds the "download my data" file. Only the user's OWN rows, and no secrets.

When you add a model that stores a user's data, add it here (and to account deletion).
"""

from datetime import datetime
from typing import Any

from apps.appointments.models import Appointment
from apps.care.models import CareLink
from apps.medications.models import DoseLog, Medication
from apps.uploads.models import Upload

from .models import NotificationSettings, User


def _person(user: User) -> str:
    return user.display_name or "Unnamed user"  # never the other person's email


def build_export(user: User, now: datetime) -> dict[str, Any]:
    medications = Medication.objects.filter(owner=user).prefetch_related("schedules")
    settings = NotificationSettings.for_user(user)
    links = CareLink.objects.filter(caregiver=user) | CareLink.objects.filter(recipient=user)

    return {
        "exported_at": now,
        "profile": {
            "id": user.pk,
            "email": user.email,
            "display_name": user.display_name,
            "timezone": user.timezone,
        },
        "notification_settings": {
            "email_enabled": settings.email_enabled,
            "push_enabled": settings.push_enabled,
            "appointment_reminder_minutes": settings.appointment_reminder_minutes,
            "missed_dose_grace_minutes": settings.missed_dose_grace_minutes,
        },
        "medications": [
            {
                "id": m.pk,
                "name": m.name,
                "dosage": m.dosage,
                "instructions": m.instructions,
                "pills_remaining": m.pills_remaining,
                "refill_threshold": m.refill_threshold,
                "active": m.active,
                "created_at": m.created_at,
                "schedules": [
                    {
                        "id": s.pk,
                        "time_of_day": s.time_of_day.strftime("%H:%M"),
                        "days_of_week": s.days_of_week,
                        "start_date": s.start_date.isoformat(),
                        "end_date": s.end_date.isoformat() if s.end_date else None,
                        "pills_per_dose": s.pills_per_dose,
                        "active": s.active,
                    }
                    for s in m.schedules.all()
                ],
            }
            for m in medications
        ],
        "dose_logs": [
            {
                "id": log.pk,
                "medication": log.medication_id,
                "schedule": log.schedule_id,
                "scheduled_for": log.scheduled_for,
                "status": log.status,
                "logged_at": log.logged_at,
                "note": log.note,
                "pills_used": log.pills_used,
            }
            for log in DoseLog.objects.filter(medication__owner=user).order_by(
                "scheduled_for", "id"
            )
        ],
        "appointments": [
            {
                "id": a.pk,
                "title": a.title,
                "type": a.type,
                "provider_name": a.provider_name,
                "location": a.location,
                "starts_at": a.starts_at,
                "duration_minutes": a.duration_minutes,
                "preparation": a.preparation,
                "notes": a.notes,
                "status": a.status,
            }
            for a in Appointment.objects.filter(owner=user)
        ],
        "uploads": [
            {
                "id": u.pk,
                "kind": u.kind,
                "original_name": u.original_name,
                "content_type": u.content_type,
                "size": u.size,
                "created_at": u.created_at,
            }
            for u in Upload.objects.filter(owner=user).order_by("created_at", "id")
        ],
        "care_links": [
            {
                "role": "caregiver" if link.caregiver_id == user.pk else "recipient",
                "person": _person(
                    link.recipient if link.caregiver_id == user.pk else link.caregiver
                ),
                "permission": link.permission,
                "status": link.status,
                "share_medications": link.share_medications,
                "share_appointments": link.share_appointments,
                "share_lab_results": link.share_lab_results,
                "share_measurements": link.share_measurements,
                "created_at": link.created_at,
            }
            for link in links.select_related("caregiver", "recipient").distinct()
        ],
    }
