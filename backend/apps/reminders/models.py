from django.conf import settings
from django.db import models


class DoseReminder(models.Model):
    """Remembers that a reminder was sent for one dose, so it is never sent twice.

    Doses are calculated from schedules and have no row of their own until they are
    logged, so the dose's identity (schedule + exact time) is what we record here.
    Email and push each have their own marker, so they are claimed and retried separately.
    """

    schedule = models.ForeignKey(
        "medications.Schedule", on_delete=models.CASCADE, related_name="reminders"
    )
    scheduled_for = models.DateTimeField()
    email_sent_at = models.DateTimeField(null=True, blank=True)
    push_sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["schedule", "scheduled_for"], name="dose_reminder_unique_per_dose"
            ),
        ]

    def __str__(self) -> str:
        return f"Reminder for {self.schedule_id} at {self.scheduled_for:%Y-%m-%d %H:%M}"


class AppointmentReminder(models.Model):
    """Remembers that a reminder was sent for one appointment at one start time.

    The start time is part of the identity, so moving an appointment to a new time
    earns a fresh reminder without any reset code.
    """

    appointment = models.ForeignKey(
        "appointments.Appointment", on_delete=models.CASCADE, related_name="reminders"
    )
    starts_at = models.DateTimeField()
    email_sent_at = models.DateTimeField(null=True, blank=True)
    push_sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["appointment", "starts_at"],
                name="appointment_reminder_unique_per_start",
            ),
        ]

    def __str__(self) -> str:
        return f"Reminder for appointment {self.appointment_id} at {self.starts_at:%Y-%m-%d %H:%M}"


class LowSupplyAlert(models.Model):
    """Remembers that a low-supply alert was sent for one downward crossing.

    `raised_at` copies Medication.low_supply_alert_raised_at. A refill clears that
    marker, and the next crossing gets a new value, so it earns a new alert.
    """

    medication = models.ForeignKey(
        "medications.Medication", on_delete=models.CASCADE, related_name="low_supply_alerts"
    )
    raised_at = models.DateTimeField()
    email_sent_at = models.DateTimeField(null=True, blank=True)
    push_sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["medication", "raised_at"], name="low_supply_alert_unique_per_crossing"
            ),
        ]

    def __str__(self) -> str:
        return f"Low-supply alert for {self.medication_id} raised {self.raised_at:%Y-%m-%d %H:%M}"


class PushSubscription(models.Model):
    """One browser or device that agreed to receive push notifications.

    `endpoint` is the browser's unique address at its push service. The two keys let us
    encrypt messages for that browser only. They are secrets: never log or return them.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="push_subscriptions"
    )
    endpoint = models.URLField(max_length=1000, unique=True)
    p256dh = models.CharField(max_length=200)
    auth = models.CharField(max_length=100)
    user_agent = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        return f"Push subscription {self.pk} of user {self.user_id}"
