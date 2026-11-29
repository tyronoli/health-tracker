from django.urls import path

from . import views

urlpatterns = [
    path("push/vapid-public-key/", views.VapidKeyView.as_view(), name="push-vapid-key"),
    path("push/subscriptions/", views.SubscriptionListView.as_view(), name="push-subscriptions"),
    path(
        "push/subscriptions/<int:pk>/",
        views.SubscriptionDetailView.as_view(),
        name="push-subscription",
    ),
    path("push/test/", views.TestPushView.as_view(), name="push-test"),
]
