from django.contrib import admin

from .models import AppointmentReminder, DoseReminder, LowSupplyAlert, PushSubscription


@admin.register(DoseReminder)
class DoseReminderAdmin(admin.ModelAdmin):
    list_display = ("schedule", "scheduled_for", "email_sent_at", "push_sent_at")


@admin.register(AppointmentReminder)
class AppointmentReminderAdmin(admin.ModelAdmin):
    list_display = ("appointment", "starts_at", "email_sent_at", "push_sent_at")


@admin.register(LowSupplyAlert)
class LowSupplyAlertAdmin(admin.ModelAdmin):
    list_display = ("medication", "raised_at", "email_sent_at", "push_sent_at")


@admin.register(PushSubscription)
class PushSubscriptionAdmin(admin.ModelAdmin):
    list_display = ("user", "user_agent", "created_at")
    exclude = ("p256dh", "auth")  # secrets: not shown in the admin
