"""Account deletion relies on the database cascading from User (see CONTEXT.md rule 15).

If a model links to User with anything other than CASCADE, deleting an account would
either fail or leave that person's data behind. This test finds such links.
"""

from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import models


def _user_links():
    """Every real foreign key or one-to-one field that points at User, as (model, field)."""
    user_model = get_user_model()
    found = []
    for model in apps.get_models():
        for field in model._meta.get_fields():
            if not (field.is_relation and field.concrete):  # skip the reverse side
                continue
            if not (field.many_to_one or field.one_to_one):
                continue
            if getattr(field, "related_model", None) is user_model:
                found.append((model, field))
    return found


def test_the_check_really_finds_the_links():
    # Guards against a test that passes only because it looked at nothing.
    names = {f"{model.__name__}.{field.name}" for model, field in _user_links()}
    assert {"Medication.owner", "Appointment.owner", "PushSubscription.user"} <= names


def test_every_relation_to_user_cascades():
    bad = [
        f"{model.__name__}.{field.name}"
        for model, field in _user_links()
        if getattr(field.remote_field, "on_delete", None) is not models.CASCADE
    ]
    assert bad == [], f"These must use on_delete=models.CASCADE: {bad}"
