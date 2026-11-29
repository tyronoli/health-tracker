from celery import shared_task

from apps.medications import doses, scheduling

from . import push_services, services


@shared_task
def send_dose_reminders() -> int:
    return services.send_dose_reminders(scheduling.current_time())


@shared_task
def send_appointment_reminders() -> int:
    return services.send_appointment_reminders(scheduling.current_time())


@shared_task
def send_low_supply_alerts() -> int:
    return services.send_low_supply_alerts(scheduling.current_time())


@shared_task
def mark_missed_doses() -> int:
    return doses.mark_missed_doses(scheduling.current_time())


@shared_task
def send_dose_push() -> int:
    return push_services.send_dose_push(scheduling.current_time())


@shared_task
def send_appointment_push() -> int:
    return push_services.send_appointment_push(scheduling.current_time())


@shared_task
def send_low_supply_push() -> int:
    return push_services.send_low_supply_push(scheduling.current_time())
